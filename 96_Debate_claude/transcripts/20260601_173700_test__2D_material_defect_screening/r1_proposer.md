# Round 1 — Proposer (탐색)

**Topic:** test: 2D material defect screening

---

이제 충분한 컨텍스트가 확보됐습니다. 제안서를 작성하겠습니다.

---

## Proposal [Round 1]

### Research Question

Universal MLIP(MACE-MP, MACE-OMAT)을 활용한 2D 반도체 재료(TMD, hBN, MXene 계열)의 점결함(point defect) 고속 스크리닝 파이프라인을 구축하고, **어떤 조합의 호스트 재료 × 결함 유형 × 전하 상태가 단일 광자 방출(SPE) 또는 스핀-큐비트 특성에 최적인가?** 를 DFT 수준의 정확도로, DFT 대비 100× 이상 빠르게 예측할 수 있는가?

---

### Methodology

**Phase 1 – 데이터셋 & 파이프라인 구축 (1~3개월)**

| 단계 | 내용 | 도구 |
|------|------|------|
| 1-A | C2DB/QPOD DB에서 2D 반도체 50종 선별 (밴드갭 > 1 eV, 실험 합성 보고됨) | Python + ASE |
| 1-B | 각 재료별 공공(vacancy), 반자리(antisite), 불순물(substitutional, N/B/C/Se) 결함 자동 생성; 슈퍼셀 크기 5×5 기준 | `pydefect` / `shakenbreak` |
| 1-C | MACE-MP-0 / MACE-OMAT로 1차 구조 완화 + 결함 형성 에너지 계산 | MACE (기존 환경 활용) |
| 1-D | MLIP 예측 결과 중 상위 30% 후보를 PBE+D3 → HSE06 DFT로 검증 | VASP |

**Phase 2 – MLIP 신뢰성 교정 (2~4개월)**

- MLIP 예측값과 DFT 기준값의 오차를 결함 유형별로 정량화
- 오차가 큰 결함 구조에 대해 active learning(AGOX 기반 구조 탐색 + MACE fine-tuning)으로 결함 특화 MLIP 재훈련
- 목표: 형성 에너지 MAE < 0.1 eV, 결함 구조 RMSD < 0.05 Å

**Phase 3 – 광학/자기 특성 스크리닝 (3~5개월)**

- HSE06 레벨에서 결함 준위(defect level), ZPL(zero-phonon line), Huang-Rhys factor 계산 (후보 ~100종)
- MLIP 포논 모드를 DFT ZPL 계산에 대입하는 혼합 워크플로우 적용 (Turiansky et al. 2025 방법론 참조)
- 스핀 삼중항(triplet) 기저 상태를 가지는 결함 필터링: `S = 1` 요건 + 영점 분열(ZFS) D > 1 GHz

**Phase 4 – 랭킹 & 물성 지도 작성**

- 목적함수: SPE 후보 = 좁은 ZPL(< 50 meV) + 높은 Debye-Waller factor + 안정적 형성 에너지
- 큐비트 후보 = ZFS + 긴 스핀 완화 시간 예측 (간접 지표)
- 결과를 인터랙티브 물성 지도(호스트 vs. 결함 유형 2D 맵)로 시각화

---

### Expected Outcomes

1. **2D 재료 50종 × 결함 유형 ~5종 = ~250개 결함 체계** 의 형성 에너지, 전하 전이 준위, 광학 특성 데이터셋 (공개 DB 기여 가능)
2. **MLIP 스크리닝 → DFT 검증** 2단계 파이프라인: DFT 단독 대비 총 계산 시간 ~80% 절감 검증
3. **신규 SPE 후보 5~10종** 발굴 (hBN 외 TMD 계열, MoSe₂-V_Se, WSe₂-C_W 등 예상)
4. 결함 특화 fine-tuned MACE 체크포인트 공개

---

### Novelty & Significance

| 기존 연구의 한계 | 본 제안의 차별점 |
|----------------|----------------|
| QPOD DB (npj 2022): PBE 수준, 82종 재료, 포논 없음 | HSE06 + MLIP 포논 혼합, 광학 스펙트럼까지 포함 |
| Berger 2025 (Small): bulk 재료 위주 MLIP 벤치마크 | 2D 재료 특유의 표면 효과·진공층 처리 문제 명시적 대응 |
| 기존 SPE 스크리닝: hBN에 집중, 재료 다양성 부족 | TMD 10종 이상을 포함한 광범위한 재료 공간 탐색 |
| MLIP 신뢰성 미검증 문제 (arxiv 2603.12183) | Active learning 기반 결함 특화 재훈련으로 오차 교정 |

**의의**: 2D 재료 기반 양자 정보 소자(단일 광자 소스, 스핀 큐비트) 설계를 위한 **재현 가능하고 확장 가능한 계산 파이프라인** 을 최초로 제시하며, 실험 그룹에 즉시 활용 가능한 우선순위 결함 후보 목록을 제공한다.

---

### Risks & Mitigations

| 위험 요소 | 영향도 | 완화 전략 |
|-----------|--------|-----------|
| Universal MLIP의 2D 재료 결함 정확도 부족 | 높음 | Phase 2 active learning fine-tuning; 초기 벤치마크로 정량화 |
| HSE06 계산 비용 (GPU 자원 제약) | 중간 | Phase 1 MLIP 필터로 후보 수를 100개 이하로 축소; 국가 HPC 신청 병행 |
| 슈퍼셀 진공층 두께에 따른 결함 준위 오차 | 중간 | 20 Å 이상 고정; image charge 보정(FNV) 일괄 적용 |
| 결함 배열 다중성(multiplicity) 누락 | 낮음 | `shakenbreak` / AGOX로 전역 최소 구조 탐색 |
| 데이터 편향 (C2DB가 특정 재료 계열 과대표) | 낮음 | 실험 합성 가능성 필터 추가 (Ehull < 0.1 eV/atom) |

---

**참조 문헌**
- [Berger et al., *Small* 2025 – Universal MLIP for defect screening](https://onlinelibrary.wiley.com/doi/full/10.1002/smll.202503956)
- [Turiansky et al., *npj Comput. Mater.* 2025 – MLIP-accelerated photoemission](https://www.nature.com/articles/s41524-025-01820-1)
- [QPOD Database, *npj Comput. Mater.* 2022](https://www.nature.com/articles/s41524-022-00730-w)
- [High-throughput triplet point defects in 2D, arXiv 2306.03095](https://arxiv.org/pdf/2306.03095)
- [Proof-Carrying MLIPs (reliability), arXiv 2603.12183](https://arxiv.org/pdf/2603.12183)
