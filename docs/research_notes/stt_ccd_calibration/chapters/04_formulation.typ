#import "../template.typ": *
= 熱ひずみ起因LOS誤差の定式化 <ch-formulation>
#purpose[機械姿勢の解析値、星観測で得る合成誤差、通信光軸に残る差動誤差を同じ符号規約で結ぶ。]

== 座標系と基準状態
12月4日の定式化 @formulation を基準とする。$F$は公称衛星固定の右手系、$I$は慣性系とする。各局所系から$F$への能動回転を$Q_i$とし、公称値$Q_i^0$は基準熱状態$cal(T)_0$と基準機構指令で定める。$S_o$はSTT光学基準、$S_m$はSTT機械基準、$L_m$はLCT機械基準、$C$はCCD外向きboresight、$T$は初期捕捉用Txの外向き光軸である。角度はrad、温度差はKを基本とし、表示時にµradへ換算する。

$ Q_i = exp([bold(d)_i^F]_times) Q_i^0,
  quad [bold(a)]_times bold(v) = bold(a) times bold(v). $ <eq-rotation>
局所回転は一次で$bold(d)_i^F=Q_i^0 bold(d)_i^"loc"$と変換してから差を取る。公称軸が異なる機器の局所成分を直接引かない。以後、上付き$F$を省略する。CCDとTxの補助横軸は校正規約で固定し、単独boresightからrollを決めたとは扱わない。受信光の伝搬方向は$C$の外向き方向と逆である。

== 三つの相対アライメントと誤差経路
#figure(include "../figures/04_alignment.typ",
  caption: [熱変形により異なる基準が異なる角度へ動く概念図（方向を誇張した模式図）。星観測は経路全体の差を測り、機械取付回転だけを測るものではない。]) <fig-alignment>

原ノートの符号を維持し、各段の一次回転差を定義する。
$ Delta bold(Theta)_"STT" = bold(d)_(S_m)-bold(d)_(S_o), quad
  Delta bold(Theta)_"bus" = bold(d)_(S_m)-bold(d)_(L_m), $
$ Delta bold(Theta)_"CCD" = bold(d)_C-bold(d)_(L_m), quad
  Delta bold(Theta)_"Tx" = bold(d)_T-bold(d)_(L_m). $ <eq-paths>
busは「STT機械−LCT機械」、CCD/Txは「光学−LCT機械」であり、名称だけから正負を判断しない。外付けCCD支持部は$Delta bold(Theta)_"CCD"$に含める。

STT–CCD、STT–LCT機械、CCD–LCT機械の相対誤差はそれぞれ
$ bold(alpha)_("SC") = bold(d)_C-bold(d)_(S_o)
  = Delta bold(Theta)_"STT"-Delta bold(Theta)_"bus"+Delta bold(Theta)_"CCD", $
$ bold(alpha)_("SL") = bold(d)_(L_m)-bold(d)_(S_o)
  = Delta bold(Theta)_"STT"-Delta bold(Theta)_"bus", quad
  bold(alpha)_("CL") = bold(d)_(L_m)-bold(d)_C = -Delta bold(Theta)_"CCD". $ <eq-relative>
従って$bold(alpha)_("SL")=bold(alpha)_("SC")+bold(alpha)_("CL")$である。LCTの名称を機械基準とTx光軸の両方へ曖昧に使わない。STT–Txの総熱回転は
$ bold(alpha)_("ST")=Delta bold(Theta)_"STT"-Delta bold(Theta)_"bus"+Delta bold(Theta)_"Tx". $ <eq-total>

有限回転では$Q_(S_o)^top Q_T$の積を保持する。公称状態の積を除いて$F$へ戻した誤差回転は
$ E_T^F=exp(-[bold(d)_(S_o)]_times) exp([bold(d)_T]_times),
  quad op("Log")(E_T^F)^"∨" = bold(d)_T-bold(d)_(S_o)+O(norm(bold(d))^2). $
一次近似の差を有限回転の厳密合成と呼ばない。

== LOS平面と既存解析値
公称外向き単位方向$bold(n)_X$と垂直平面の直交基底$U_X=[bold(u)_X, bold(v)_X]$に対して
$ bold(beta)_X=H_X bold(alpha)_(S X), quad
  H_X=-U_X^top [bold(n)_X]_times. $ <eq-projection>
既存hand配置の$bold(n)=(0,0,-1)^top$、CADの$+X,+Y$を横基底とすると、$bold(beta)=(-alpha_y,alpha_x)^top$となる。CSVのLOS x/yは回転ベクトルのx/yそのものではない。

*既存確認：* FEMの代表節点回転を用いた教師量は
$ bold(y)_"FEM" approx H(bold(d)_(L_m)-bold(d)_(S_m))=-H Delta bold(Theta)_"bus". $
これはSTT内部やCCD・Tx内部の総熱誤差を含む光学真値ではない。代表点間の並進傾きは内部構造線の傾きであり、遠方の並進寄与はリンク距離$rho$で割る別項となる。生成モデルでも出力のCAD角度平面とSTT局所系は区別する。

== 星観測方程式と符号の固定
*提案：* 星表・光行差等を補正した恒星方向を$bold(s)_j^I$、STTによる慣性→光学基準の姿勢を$R_(S I)$、公称STT→CCD変換を$R_(C S)^0$とする。既知の指向機構運動もこの変換に含める。公称予測星方向は
$ bold(p)_(j,k)^0=R_(C S)^0 R_(S I)(t_k) bold(s)_j^I. $
画素軸の反転を校正済みとした仮想ピンホール投影を$pi (bold(p), bold(kappa))=(f_x p_x/p_z+c_x,f_y p_y/p_z+c_y)^top$と定義し、観測残差を「実測画素−公称予測画素」とする。実装では歪みも含める。微小相対回転をカメラ系へ移すと、一次で
$ bold(p)_(j,k) approx bold(p)_(j,k)^0
  +[bold(p)_(j,k)^0]_times (Q_C^0)^top bold(alpha)_("SC")(t_k), $
$ bold(r)_(j,k)=G_(j,k) bold(alpha)_("SC")(t_k)
  +J_(kappa,j,k) delta bold(kappa)_k+bold(nu)_(j,k), quad
  G_(j,k)=J_(pi,j,k)[bold(p)_(j,k)^0]_times (Q_C^0)^top. $ <eq-observation>
この$bold(r)$は画素単位であり、$G$もpixel/radを持つ。角度へ換算する場合は残差と共分散を同じヤコビアンで変換する。上式はSTT誤差がない公称幾何からの導出であり、実際のSTT姿勢誤差・同期・星表誤差は$bold(nu)$に入る。boresight回転へ既に含めた内部光学変化を、$delta bold(kappa)$へ重複計上しない。主点とboresightの縮退には基準拘束・地上校正を用意する。

== 可観測性と残留する内部アライメント
#figure(include "../figures/05_observability.typ",
  caption: [観測できる合成量と、分離・推定に追加情報が必要な量（模式図）。星像が精密でもCCD–Tx/Rxの全変動が直接わかるわけではない。]) <fig-observability>

一つの恒星の一時刻の観測行列は最大rank 2で、星方向まわり回転を拘束できない。非平行な星方向、既知の姿勢変更、複数時刻の拘束が必要となる。多時刻を用いる場合、その間のアライメント変化を同一モデルで記述できる必要もある。相対観測だけから各機器に共通な絶対回転や、STT内部・bus・CCD側の各寄与を分離することはできない。

観測した合成回転を$hat(bold(alpha))_("SC")$で補正する場合、Txの残差は共通系で
$ bold(beta)_(T,"res")=H_T (bold(alpha)_("SC")-hat(bold(alpha))_("SC")
       +bold(alpha)_("CT")), quad
  bold(alpha)_("CT")=bold(d)_T-bold(d)_C
       =Delta bold(Theta)_"Tx"-Delta bold(Theta)_"CCD". $ <eq-residual>
CCDとTxが非平行なら、各二次元投影値を直接引かず、この共通回転から$H_T$へ投影する。二軸のみを推定する簡略化には公称軸・rollの既知条件が必要である。

QD基準の等価回転を$bold(d)_Q$、通信Rxの最適結合軸を$bold(d)_R$とすれば、$bold(d)_T-bold(d)_Q$と$bold(d)_R-bold(d)_Q$はQD–Tx/Rxの差動項である。点角で扱えない結合効率・波面・焦点の変動は別の光学伝達を要する。QD中心、CCD中心、Rx最適結合点、Tx正指向を同一と置くには個別の根拠が必要である。

#closing[STT–CCDは合成光学アライメントを拘束し、FEMのbus代理とは学習対象が違う。CCD–Tx/Rxの差動項は星校正後も残る。][観測幾何、内部標定の拘束、機構角の公称変換、二軸近似の条件、指令への符号接続を実機仕様に合わせて確定する。]
