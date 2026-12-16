# PCA実行記録

実行日時: 2026-12-15T14:51:55

手順は `docs/research_notes/261215_PCAによる温度分布と熱LOSの分析.md`。
全ケースで平均を引いたPCAは図示と比較用である。予測の平均、主成分、回帰係数は、評価ケースを除いた学習側だけで求め直した。

## 入力

- モデル: `generated_bus`
- 図面: `C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model_generated\research_thermal_model_generated.dwg`
- SINDA: `C:\Users\Hide\v2_Thermal_Desktop_Models\research_thermal_model_generated\transient`
- LOS: `C:\Users\Hide\repository\thermal-deformation-optcomm\results\femap_deformation\generated`
- 節点: 150（6面×25）。機器節点は除いた。
- 時刻: 903行（04, 05, 09、各301時刻）。
- Case 08: SINDA False、LOS False。今回の行列には入れていない。

主成分の符号は、節点重みの絶対値が最大の成分が正になる向きにそろえた。
面平均は端点を半分にした2次元台形則。面内差は面中央を通る線の両端で、機体の正側から負側を引いた。
梁のY一次モーメントは、MY面とPY面の中間を y = 0 とし、MX・PX・MY・PYの4面で y T を台形則の面積重みで積分した値である。単位は K m²。
相関は、その量の標準偏差が温度で 0.001 °C 未満、一次モーメントで 1e-6 K m² 未満のとき計算していない。

| case | 照射面 | power_mode | case_group | use_for_model | 光学 | SINDA時刻 | LOS |
|---|---|---|---|---|---|---:|---:|
| 04 | MY | ALL_HEAT | sensitivity | exclude | MX=alodine1000, MY=0p5, MZ=alodine1000, PX=alodine1000, PY=alodine1000, PZ=alodine1000 | 301 | 301 |
| 05 | PX | ALL_HEAT | sensitivity | exclude | MX=alodine1000, MY=Black, MZ=alodine1000, PX=0p5, PY=alodine1000, PZ=alodine1000 | 301 | 301 |
| 09 | MX | ALL_HEAT | sensitivity | exclude | MX=0p5, MY=Black, MZ=alodine1000, PX=alodine1000, PY=alodine1000, PZ=alodine1000 | 301 | 301 |

除いたサブモデル:

- Case 04: LCT, PCDU, PROP, STT
- Case 05: LCT, PCDU, PROP, STT
- Case 09: LCT, PCDU, PROP, STT

## 図示用PCAの寄与率

| 主成分 | 全時刻 | 累積 | ケース内変動 | 累積 |
|---:|---:|---:|---:|---:|
| 1 | 97.163% | 97.163% | 41.780% | 41.780% |
| 2 | 2.669% | 99.831% | 31.659% | 73.439% |
| 3 | 0.107% | 99.938% | 21.361% | 94.799% |
| 4 | 0.057% | 99.995% | 4.412% | 99.212% |
| 5 | 0.003% | 99.998% | 0.456% | 99.668% |
| 6 | 0.001% | 99.999% | 0.267% | 99.935% |

## 学習側で選んだ主成分数と評価誤差

`selection` が inner_cv の行は、評価ケースを見ずに選んだkである。図の丸印と同じ行。

| 評価 | モデル | k | 選択 | RMSE θx | RMSE θy | 平均誤差 θx | 平均誤差 θy | 平均除去RMS θx | 平均除去RMS θy |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| 04 | baseline |  |  | 311.04 | 89.37 | 307.71 | 87.88 | 45.41 | 16.22 |
| 04 | pcr | 20 | inner_cv | 4.33 | 5.19 | -4.32 | 5.18 | 0.34 | 0.31 |
| 04 | pls | 20 | inner_cv | 2.56 | 1.71 | -2.55 | 1.68 | 0.25 | 0.29 |
| 05 | baseline |  |  | 37.90 | 16.30 | -35.16 | -15.70 | 14.15 | 4.39 |
| 05 | pcr | 20 | inner_cv | 2.19 | 1.20 | -0.82 | 0.96 | 2.03 | 0.73 |
| 05 | pls | 20 | inner_cv | 2.19 | 3.40 | -1.21 | 3.30 | 1.83 | 0.83 |
| 09 | baseline |  |  | 60.63 | 12.39 | -59.32 | -11.47 | 12.54 | 4.68 |
| 09 | pcr | 20 | inner_cv | 1.80 | 2.28 | 1.06 | 1.96 | 1.45 | 1.15 |
| 09 | pls | 20 | inner_cv | 1.59 | 1.29 | 1.26 | 1.25 | 0.98 | 0.30 |

## 全ケースで絶対相関が大きい組

- PC1 と mean_temp_c: 1.000
- PC2 と dT_center_x: -1.000
- PC2 と dT_face_x: -1.000
- PC2 と dT_PZ_x: -0.996
- PC2 と dT_MZ_x: -0.996
- PC1 と dT_MZ_y: -0.988
- PC1 と dT_PZ_y: -0.987
- PC1 と dT_MX_y: -0.987

予測誤差の全候補は `loo_metrics.csv`。評価ケースで最小だったkは性能として採用していない。

再実行: `python scripts/analyze_pca_thermal_los.py`
