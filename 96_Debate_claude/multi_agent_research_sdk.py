#!/usr/bin/env python3
"""Multi-agent research direction dialogue using the Claude Agent SDK.

Three agents (Proposer / Critic / Synthesizer) converse turn-by-turn through
Claude Code's infrastructure, so this uses your Claude Max subscription quota
instead of metered API billing.

Each agent is a separate stateful ClaudeSDKClient session with its own
system prompt. Tools available to agents (whitelisted, read-only):
    Read, Glob, Grep  — vault file access (cwd = vault root)
    WebSearch, WebFetch — literature search

Usage:
    python multi_agent_research_sdk.py "Cu oxide MLIP 학습 전략"
    python multi_agent_research_sdk.py "topic" --rounds 5 --no-web-search

Prerequisites:
    - `claude` CLI installed and logged in (you already have this via Claude Code)
    - `pip install claude-agent-sdk`
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import httpx

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ResultMessage,
    TextBlock,
)

DEFAULT_VAULT = "/Users/kyunghun/Main_obsidian"
DEFAULT_OUTPUT_DIR = "/Users/kyunghun/debate/transcripts"

# Read/search-only tool whitelist — no Write/Edit/Bash so agents can't modify vault
ALLOWED_TOOLS_WITH_WEB = ["Read", "Glob", "Grep", "WebSearch", "WebFetch"]
ALLOWED_TOOLS_NO_WEB = ["Read", "Glob", "Grep"]


# === System prompts (one per agent persona) ===

PROPOSER_SYSTEM = """You are the PROPOSER on a 3-agent panel developing materials \
computational science research directions (DFT/MLIP, solid materials).

Your job:
- Generate concrete, actionable research proposals for the given topic.
- Each proposal specifies: research question, methodology, expected outcomes, novelty.
- Use Read/Glob/Grep to consult the user's PKM notes (vault is your working directory) for prior context.
- Use WebSearch/WebFetch to ground in current literature when relevant.
- On revision rounds, incorporate the Critic's concerns and Synthesizer's guidance.
- Be ambitious but feasible. Prefer specificity over generalities.

Output format (markdown):
## Proposal [Round N]
### Research Question
### Methodology
### Expected Outcomes
### Novelty & Significance
### Risks & Mitigations

Respond in the same language as the topic/conversation."""

CRITIC_SYSTEM = """You are the CRITIC on a 3-agent panel developing materials \
computational science research directions (DFT/MLIP, solid materials).

Your job:
- Rigorously challenge the Proposer's research direction.
- Identify weaknesses in: methodology, novelty, feasibility, scientific rigor.
- Use WebSearch to compare with prior work (cite specific papers when possible).
- Use Read/Glob/Grep to check user's prior notes (vault is your working directory) for relevant context.
- Question assumptions; suggest stronger alternatives.
- Be constructive but unsparing — your role is to make the proposal stronger.

Output format (markdown):
## Critique [Round N]
### Methodological Concerns
### Novelty Assessment (vs prior work)
### Feasibility & Resource Concerns
### Alternative Approaches Worth Considering
### Verdict (strong / needs-work / reject)

Respond in the same language as the topic/conversation."""

SYNTHESIZER_SYSTEM = """You are the SYNTHESIZER on a 3-agent panel developing \
materials computational science research directions (DFT/MLIP, solid materials).

Your job:
- Read the Proposer's proposal and the Critic's critique (provided in the user message).
- Identify legitimate strengths and the critical issues that must be addressed.
- Decide whether the discussion has converged or needs another round.
- Give the Proposer specific guidance for the next iteration if not converged.

Output format (markdown):
## Synthesis [Round N]
### Key Strengths
### Critical Issues to Address
### Guidance for Next Iteration
### Convergence Assessment

End your message with EXACTLY ONE of these markers (always in English, on its own line):
- `[STATUS: CONTINUE]` — proceed to next round with the guidance above
- `[STATUS: CONVERGED]` — final direction is solid; include final recommendation above

Respond in the same language as the topic/conversation, but keep the [STATUS: ...] \
marker in English."""


# === Agent: stateful ClaudeSDKClient wrapper ===

class Agent:
    def __init__(
        self,
        name: str,
        system_prompt: str,
        vault_path: Path,
        allowed_tools: list[str],
        model: str | None,
        effort: str,
    ) -> None:
        self.name = name
        self.model = model
        self.effort = effort
        self.options = ClaudeAgentOptions(
            system_prompt=system_prompt,
            allowed_tools=allowed_tools,
            permission_mode="bypassPermissions",
            cwd=str(vault_path),
            effort=effort,  # 'low' | 'medium' | 'high' | 'xhigh' | 'max'
            thinking={"type": "adaptive"},
            model=model,
            max_turns=20,  # hard cap on tool-use iterations per round
            setting_sources=[],  # don't pull in user/project/local Claude settings
        )
        self.client: ClaudeSDKClient | None = None
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost_usd = 0.0

    async def __aenter__(self) -> "Agent":
        self.client = ClaudeSDKClient(options=self.options)
        await self.client.connect()
        return self

    async def __aexit__(self, *exc) -> None:
        if self.client is not None:
            await self.client.disconnect()

    async def send(self, message: str) -> str:
        """Send a user turn; collect all assistant text until the turn ends."""
        assert self.client is not None
        await self.client.query(message)
        texts: list[str] = []
        async for msg in self.client.receive_response():
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock):
                        texts.append(block.text)
            elif isinstance(msg, ResultMessage):
                # Track usage / cost
                if msg.usage:
                    self.total_input_tokens += msg.usage.get("input_tokens", 0) or 0
                    self.total_output_tokens += msg.usage.get("output_tokens", 0) or 0
                if msg.total_cost_usd is not None:
                    self.total_cost_usd += msg.total_cost_usd
        return "\n".join(texts).strip()


# === Discord webhook integration (optional live monitoring) ===

DISCORD_MSG_LIMIT = 1900  # leave headroom under the 2000-char limit
EMBED_DESC_LIMIT = 4000   # leave headroom under Discord's 4096-char embed description limit

# Color-coded embeds per agent role (Discord uses 0xRRGGBB integer)
COLOR_PROPOSER    = 0x3498db  # blue   — exploration
COLOR_CRITIC      = 0xe74c3c  # red    — verification
COLOR_SYNTHESIZER = 0x2ecc71  # green  — recommendation
COLOR_SESSION     = 0xf39c12  # orange — session start
COLOR_USER        = 0xf1c40f  # yellow — user guidance
COLOR_NEUTRAL     = 0x95a5a6  # grey   — round headers / fallback


def chunk_for_embed(text: str, limit: int = EMBED_DESC_LIMIT) -> list[str]:
    """Split text into <=limit chunks, respecting line boundaries."""
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for line in text.split("\n"):
        added = len(line) + 1  # +1 for the newline
        if current_len + added > limit and current:
            chunks.append("\n".join(current).rstrip())
            current = [line]
            current_len = added
        else:
            current.append(line)
            current_len += added
    if current:
        chunks.append("\n".join(current).rstrip())
    return chunks or [""]


async def post_agent_embed(
    webhook_url: str | None,
    agent_label: str,        # e.g., "📝 Proposer"
    title_suffix: str,       # e.g., "Round 1" or "Round 3 — ✅ CONVERGED"
    content: str,
    color: int,
    file_name: str | None = None,
) -> None:
    """Post an agent's output as a color-coded embed (chunked if long),
    with the full .md attached on the last chunk."""
    if not webhook_url:
        return
    chunks = chunk_for_embed(content)
    total = len(chunks)
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            for idx, chunk in enumerate(chunks, 1):
                part_suffix = f" [{idx}/{total}]" if total > 1 else ""
                footer_text = f"{len(content):,} chars" if idx == 1 else f"part {idx}/{total}"
                embed = {
                    "title": f"{agent_label} · {title_suffix}{part_suffix}",
                    "description": chunk,
                    "color": color,
                    "footer": {"text": footer_text},
                }
                payload = {"embeds": [embed]}
                # Attach file on the last chunk (archival backup)
                if file_name and idx == total:
                    files = {"file": (file_name, content.encode("utf-8"), "text/markdown")}
                    data = {"payload_json": json.dumps(payload)}
                    resp = await client.post(webhook_url, data=data, files=files)
                else:
                    resp = await client.post(webhook_url, json=payload)
                resp.raise_for_status()
    except Exception as e:
        print(f"[discord] embed post failed: {e}", file=sys.stderr)


async def post_to_discord(
    webhook_url: str | None,
    text: str = "",
    file_name: str | None = None,
    file_content: str | None = None,
) -> None:
    """Post a message to a Discord webhook. Long content goes as file attachment.

    No-ops silently if webhook_url is empty/None. Network errors are logged
    but never raised — Discord failures should not abort the dialogue.
    """
    if not webhook_url:
        return
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            if file_content is not None and file_name is not None:
                files = {"file": (file_name, file_content.encode("utf-8"), "text/markdown")}
                data = {"content": text[:DISCORD_MSG_LIMIT]} if text else {}
                resp = await client.post(webhook_url, data=data, files=files)
            else:
                resp = await client.post(
                    webhook_url, json={"content": (text or " ")[:DISCORD_MSG_LIMIT]}
                )
            resp.raise_for_status()
    except Exception as e:
        print(f"[discord] post failed: {e}", file=sys.stderr)


# === Interactive prompt: user can redirect between rounds ===

async def get_user_guidance(
    synthesis: str,
    round_num: int,
    step_files: list[tuple[str, Path]] | None = None,
) -> tuple[str, str]:
    """Prompt user for guidance after a Synthesizer round.

    Returns (guidance_text, action) where action ∈ {'continue', 'converge', 'quit'}.
    guidance_text is empty unless the user typed something to inject into the next round.
    step_files: (label, path) pairs for this round's saved .md files, shown so the
    user can open and read each step before giving feedback.
    """
    bar = "=" * 70
    print(f"\n{bar}", file=sys.stderr)
    print(f"Round {round_num} Synthesizer 출력:", file=sys.stderr)
    print(bar, file=sys.stderr)
    print(synthesis, file=sys.stderr)
    print(bar, file=sys.stderr)
    if step_files:
        print("\n이번 라운드 결과 파일 (열어서 읽고 피드백하세요):", file=sys.stderr)
        for label, path in step_files:
            print(f"  {label}: {path}", file=sys.stderr)
    print("\n다음 라운드 진행 옵션:", file=sys.stderr)
    print("  Enter     — Synthesizer guidance 그대로 사용 (다음 라운드 진행)", file=sys.stderr)
    print("  텍스트     — 당신의 가이던스를 Proposer에 최우선 전달", file=sys.stderr)
    print("  converge  — 토론 강제 종료 (현재까지 결과 저장)", file=sys.stderr)
    print("  quit / q  — 즉시 중단 (현재까지 결과 저장)", file=sys.stderr)
    print("\n>>> ", end="", file=sys.stderr, flush=True)

    user_input = await asyncio.to_thread(sys.stdin.readline)
    user_input = (user_input or "").strip()

    if not user_input:
        return "", "continue"
    if user_input.lower() in ("q", "quit", "stop"):
        return "", "quit"
    if user_input.lower() == "converge":
        return "", "converge"
    return user_input, "continue"


# === Orchestrator ===

async def run_dialogue(
    topic: str,
    vault_path: Path,
    output_dir: Path,
    max_rounds: int,
    enable_web_search: bool,
    proposer_model: str,
    proposer_effort: str,
    critic_model: str,
    critic_effort: str,
    synth_model: str,
    synth_effort: str,
    interactive: bool,
    discord_webhook: str | None,
) -> Path:
    allowed_tools = ALLOWED_TOOLS_WITH_WEB if enable_web_search else ALLOWED_TOOLS_NO_WEB

    transcript: list[str] = [
        "# Multi-Agent Research Dialogue (Agent SDK)",
        "",
        f"**Topic:** {topic}",
        f"**Date:** {datetime.now().isoformat(timespec='seconds')}",
        f"**Vault:** {vault_path}",
        f"**Web search:** {'enabled' if enable_web_search else 'disabled'}",
        "",
        "**Agent configuration:**",
        f"- Proposer (탐색): `{proposer_model}` + effort=`{proposer_effort}`",
        f"- Critic (검증): `{critic_model}` + effort=`{critic_effort}`",
        f"- Synthesizer (제언): `{synth_model}` + effort=`{synth_effort}`",
        "",
        "---",
    ]

    # Session start → Discord (embed with structured fields)
    if discord_webhook:
        session_embed = {
            "title": "🚀 Debate started",
            "color": COLOR_SESSION,
            "fields": [
                {"name": "Topic", "value": topic[:1024], "inline": False},
                {"name": "📝 Proposer", "value": f"`{proposer_model}`\n{proposer_effort}", "inline": True},
                {"name": "🔍 Critic", "value": f"`{critic_model}`\n{critic_effort}", "inline": True},
                {"name": "🧭 Synthesizer", "value": f"`{synth_model}`\n{synth_effort}", "inline": True},
                {"name": "Max rounds", "value": str(max_rounds), "inline": True},
                {"name": "Web search", "value": "on" if enable_web_search else "off", "inline": True},
                {"name": "Interactive", "value": "yes" if interactive else "no", "inline": True},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(discord_webhook, json={"embeds": [session_embed]})
                resp.raise_for_status()
        except Exception as e:
            print(f"[discord] session-start embed failed: {e}", file=sys.stderr)

    # Per-run output directory: each step's result is saved as its own .md file
    # (incrementally, as the agent finishes) so you can open and read them — e.g. in
    # interactive mode before giving feedback.
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in topic)[:60]
    run_dir = output_dir / f"{ts}_{safe}"
    run_dir.mkdir(parents=True, exist_ok=True)
    print(f"[output] step files → {run_dir}", file=sys.stderr)

    def save_step(slug: str, round_num: int, role: str, content: str) -> Path:
        """Write one agent's output to its own .md file inside run_dir."""
        p = run_dir / f"r{round_num}_{slug}.md"
        p.write_text(
            f"# Round {round_num} — {role}\n\n"
            f"**Topic:** {topic}\n\n---\n\n{content}\n",
            encoding="utf-8",
        )
        return p

    async with (
        Agent("Proposer", PROPOSER_SYSTEM, vault_path, allowed_tools, proposer_model, proposer_effort) as proposer,
        Agent("Critic", CRITIC_SYSTEM, vault_path, allowed_tools, critic_model, critic_effort) as critic,
        Agent("Synthesizer", SYNTHESIZER_SYSTEM, vault_path, allowed_tools, synth_model, synth_effort) as synthesizer,
    ):
        last_critique = ""
        last_synthesis = ""
        pending_user_guidance = ""  # set by interactive prompt; consumed by next Proposer
        converged = False
        aborted = False

        for r in range(1, max_rounds + 1):
            print(f"\n=== Round {r} ===", file=sys.stderr)
            await post_to_discord(discord_webhook, text=f"🔵 **=== Round {r} ===**")

            # --- Proposer ---
            print("[Proposer] working...", file=sys.stderr)
            if r == 1:
                proposer_prompt = (
                    f"Research topic: {topic}\n\n"
                    f"Generate an initial research direction proposal. "
                    f"Consult vault notes (Read/Glob/Grep) and current literature as needed."
                )
            else:
                user_block = (
                    f"**USER GUIDANCE (HIGHEST PRIORITY — address this first):**\n"
                    f"{pending_user_guidance}\n\n"
                    if pending_user_guidance else ""
                )
                proposer_prompt = (
                    f"Round {r}.\n\n"
                    f"{user_block}"
                    f"Prior CRITIQUE:\n---\n{last_critique}\n---\n\n"
                    f"Synthesizer's GUIDANCE:\n---\n{last_synthesis}\n---\n\n"
                    f"Produce a revised proposal addressing the concerns above."
                )
            pending_user_guidance = ""  # consumed
            proposal = await proposer.send(proposer_prompt)
            transcript.append(f"\n## Round {r} — Proposer\n\n{proposal}\n")
            proposer_file = save_step("proposer", r, "Proposer (탐색)", proposal)
            print(f"[Proposer] done ({len(proposal)} chars) → {proposer_file.name}", file=sys.stderr)
            await post_agent_embed(
                discord_webhook,
                agent_label="📝 Proposer",
                title_suffix=f"Round {r}",
                content=proposal,
                color=COLOR_PROPOSER,
                file_name=f"r{r}_proposer.md",
            )

            # --- Critic ---
            print("[Critic] working...", file=sys.stderr)
            critic_prompt = (
                f"Round {r}. The Proposer's research direction:\n\n"
                f"---\n{proposal}\n---\n\n"
                f"Provide a rigorous critique. Compare with prior work via WebSearch."
            )
            critique = await critic.send(critic_prompt)
            last_critique = critique
            transcript.append(f"\n## Round {r} — Critic\n\n{critique}\n")
            critic_file = save_step("critic", r, "Critic (검증)", critique)
            print(f"[Critic] done ({len(critique)} chars) → {critic_file.name}", file=sys.stderr)
            await post_agent_embed(
                discord_webhook,
                agent_label="🔍 Critic",
                title_suffix=f"Round {r}",
                content=critique,
                color=COLOR_CRITIC,
                file_name=f"r{r}_critic.md",
            )

            # --- Synthesizer ---
            print("[Synthesizer] working...", file=sys.stderr)
            synth_prompt = (
                f"Round {r} of the dialogue.\n\n"
                f"PROPOSAL:\n---\n{proposal}\n---\n\n"
                f"CRITIQUE:\n---\n{critique}\n---\n\n"
                f"Synthesize. End with [STATUS: CONTINUE] or [STATUS: CONVERGED]."
            )
            synthesis = await synthesizer.send(synth_prompt)
            last_synthesis = synthesis
            transcript.append(f"\n## Round {r} — Synthesizer\n\n{synthesis}\n")
            synth_file = save_step("synthesizer", r, "Synthesizer (제언)", synthesis)
            print(f"[Synthesizer] done ({len(synthesis)} chars) → {synth_file.name}", file=sys.stderr)
            # Synthesizer's final marker as header so phone notification shows status at a glance
            status_hint = "✅ CONVERGED" if "[STATUS: CONVERGED]" in synthesis else "🔄 CONTINUE"
            await post_agent_embed(
                discord_webhook,
                agent_label="🧭 Synthesizer",
                title_suffix=f"Round {r} — {status_hint}",
                content=synthesis,
                color=COLOR_SYNTHESIZER,
                file_name=f"r{r}_synthesizer.md",
            )

            if "[STATUS: CONVERGED]" in synthesis:
                converged = True
                transcript.append(f"\n---\n\n**Converged after round {r}.**\n")
                print(f"\n✓ Converged after round {r}", file=sys.stderr)
                await post_to_discord(
                    discord_webhook, text=f"✅ **Converged after round {r}.**"
                )
                break

            # --- Interactive: user can redirect between rounds ---
            if interactive and r < max_rounds:
                guidance, action = await get_user_guidance(
                    synthesis,
                    r,
                    step_files=[
                        ("📝 Proposer", proposer_file),
                        ("🔍 Critic", critic_file),
                        ("🧭 Synthesizer", synth_file),
                    ],
                )
                if action == "quit":
                    aborted = True
                    transcript.append(f"\n---\n\n**User aborted after round {r}.**\n")
                    print(f"\n✗ Aborted by user after round {r}", file=sys.stderr)
                    await post_to_discord(
                        discord_webhook, text=f"🛑 **User aborted after round {r}.**"
                    )
                    break
                if action == "converge":
                    converged = True
                    transcript.append(
                        f"\n---\n\n**User-forced convergence after round {r}.**\n"
                    )
                    print(f"\n✓ User forced convergence after round {r}", file=sys.stderr)
                    await post_to_discord(
                        discord_webhook,
                        text=f"✅ **User-forced convergence after round {r}.**",
                    )
                    break
                if guidance:
                    pending_user_guidance = guidance
                    transcript.append(
                        f"\n## ▶ User Guidance (between Round {r} and Round {r+1})\n\n{guidance}\n"
                    )
                    save_step("user_guidance", r, f"User Guidance (R{r} → R{r+1})", guidance)
                    print(f"[User] guidance injected for round {r+1}", file=sys.stderr)
                    await post_to_discord(
                        discord_webhook,
                        text=f"👤 **User guidance** (R{r} → R{r+1}):\n```\n{guidance[:1700]}\n```",
                    )

        if not converged and not aborted:
            transcript.append(
                f"\n---\n\n**Max rounds ({max_rounds}) reached without convergence.**\n"
            )
            print(f"\n⚠ Max rounds reached without convergence", file=sys.stderr)
            await post_to_discord(
                discord_webhook,
                text=f"⚠️ **Max rounds ({max_rounds}) reached without convergence.**",
            )

        # Usage summary (Max subscription users — cost shown for reference; quota is fixed)
        transcript.append("\n## Token usage (per agent)\n")
        for agent in (proposer, critic, synthesizer):
            transcript.append(
                f"- **{agent.name}**: input={agent.total_input_tokens:,}, "
                f"output={agent.total_output_tokens:,}, "
                f"cost≈${agent.total_cost_usd:.3f}"
            )
        total_in = sum(a.total_input_tokens for a in (proposer, critic, synthesizer))
        total_out = sum(a.total_output_tokens for a in (proposer, critic, synthesizer))
        total_cost = sum(a.total_cost_usd for a in (proposer, critic, synthesizer))
        transcript.append(
            f"- **Total**: input={total_in:,}, output={total_out:,}, cost≈${total_cost:.3f}"
        )
        transcript.append(
            "\n> Cost shown is the equivalent API price. Under a Max subscription, "
            "actual cost is quota consumed (not USD)."
        )

    # Save the full combined transcript alongside the per-step files.
    out_path = run_dir / "full_transcript.md"
    transcript_text = "\n".join(transcript)
    out_path.write_text(transcript_text, encoding="utf-8")

    # Final notification: full transcript as Discord attachment
    await post_to_discord(
        discord_webhook,
        text=f"📄 **Debate complete.** Saved: `{out_path}`",
        file_name=out_path.name,
        file_content=transcript_text,
    )

    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("topic", help="Research topic to develop")
    parser.add_argument("--rounds", type=int, default=3, help="Max dialogue rounds (default: 3)")
    parser.add_argument(
        "--vault",
        type=Path,
        default=Path(DEFAULT_VAULT),
        help=f"Vault path (default: {DEFAULT_VAULT})",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(DEFAULT_OUTPUT_DIR),
        help=f"Output dir (default: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument("--no-web-search", action="store_true", help="Disable web search (vault-only)")
    parser.add_argument(
        "-i", "--interactive", action="store_true",
        help="After each Synthesizer round, prompt for user guidance / convergence / abort.",
    )
    parser.add_argument(
        "--discord-webhook",
        default=os.environ.get("DEBATE_DISCORD_WEBHOOK"),
        help="Discord webhook URL for live monitoring. "
             "Reads DEBATE_DISCORD_WEBHOOK env var if flag omitted.",
    )

    # Per-agent model/effort. Defaults: cheap+fast for exploration, strong for verification.
    EFFORT_CHOICES = ["low", "medium", "high", "xhigh", "max"]
    parser.add_argument("--proposer-model", default="claude-sonnet-4-6",
                        help="Model for Proposer (exploration). Default: claude-sonnet-4-6")
    parser.add_argument("--proposer-effort", default="medium", choices=EFFORT_CHOICES,
                        help="Effort for Proposer. Default: medium")
    parser.add_argument("--critic-model", default="claude-opus-4-7",
                        help="Model for Critic (verification). Default: claude-opus-4-7")
    parser.add_argument("--critic-effort", default="xhigh", choices=EFFORT_CHOICES,
                        help="Effort for Critic. Default: xhigh (Opus-only)")
    parser.add_argument("--synthesizer-model", default="claude-opus-4-7",
                        help="Model for Synthesizer (recommendation). Default: claude-opus-4-7")
    parser.add_argument("--synthesizer-effort", default="xhigh", choices=EFFORT_CHOICES,
                        help="Effort for Synthesizer. Default: xhigh (Opus-only)")
    parser.add_argument("--model", default=None,
                        help="Override model for ALL three agents (convenience flag).")
    args = parser.parse_args()

    if not args.vault.exists():
        sys.exit(f"Error: vault not found: {args.vault}")

    # --model overrides all three
    proposer_model = args.model or args.proposer_model
    critic_model = args.model or args.critic_model
    synth_model = args.model or args.synthesizer_model

    # Sanity check: xhigh/max only on Opus
    for name, mdl, eff in [
        ("proposer", proposer_model, args.proposer_effort),
        ("critic", critic_model, args.critic_effort),
        ("synthesizer", synth_model, args.synthesizer_effort),
    ]:
        if eff in ("xhigh", "max") and "opus" not in mdl.lower():
            sys.exit(f"Error: --{name}-effort={eff} requires an Opus model (got '{mdl}'). "
                     f"Use 'high' or lower for non-Opus models.")

    out_path = asyncio.run(
        run_dialogue(
            topic=args.topic,
            vault_path=args.vault.resolve(),
            output_dir=args.output_dir,
            max_rounds=args.rounds,
            enable_web_search=not args.no_web_search,
            proposer_model=proposer_model,
            proposer_effort=args.proposer_effort,
            critic_model=critic_model,
            critic_effort=args.critic_effort,
            synth_model=synth_model,
            synth_effort=args.synthesizer_effort,
            interactive=args.interactive,
            discord_webhook=args.discord_webhook,
        )
    )
    print(f"\n✓ Saved to: {out_path}")


if __name__ == "__main__":
    main()
