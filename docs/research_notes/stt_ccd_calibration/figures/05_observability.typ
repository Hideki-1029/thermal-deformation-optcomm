#import "../template.typ": *
#grid(columns: (1fr, 1fr), gutter: 8pt,
 node[星像＋STTで観測する合成量\ αSC = STT内部 − bus + CCD側\ 星方向に垂直な成分を拘束],
 node[この観測だけでは分離できない量\ STT内部 / bus / CCD側の各寄与\ 共通回転・単一星方向まわり回転])
#v(6pt)
#flow[観測したSTT–CCD\ 合成誤差の予測残差][補正後のTx誤差へ加算\ CCD–Txの差動変動][別途確認する内部誤差\ QD–Rx / QD–Tx\ 星像だけでは直接観測不可]
