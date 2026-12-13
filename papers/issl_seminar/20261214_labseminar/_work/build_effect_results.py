"""Explain identification, show uncompensated baselines, and plot sensor counts."""
from pathlib import Path
from io import BytesIO
from datetime import datetime
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
from copy import deepcopy
import json,re,posixpath
import numpy as np
import pandas as pd
from lxml import etree
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.enum.text import PP_ALIGN
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.chart import XL_MARKER_STYLE,XL_AXIS_CROSSES
from pptx.opc.packuri import PackURI
from pptx.oxml.xmlchemy import OxmlElement
from build_first4 import text,box,line,notes,NAVY,BLUE,TEAL,ORANGE,GRAY,LIGHT,BORDER,WHITE,PALE_ORANGE
from build_slides5_8 import chart,PURPLE
from build_model3 import eq

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
TARGET=HERE.parent/'20261214_labseminar_takamoto.pptx'
STATE=HERE/'effect_results_manifest.json'
RESULTS=ROOT/'results/femap_deformation/comparisons'
I=Inches


def frame(prs,title,section,num,slide=None):
    if slide is None:
        slide=prs.slides.add_slide(prs.slides[3].slide_layout)
    for sh in list(slide.shapes):
        sh._element.getparent().remove(sh._element)
    text(slide,section,.6,.33,20,.42,20,GRAY)
    text(slide,title,1.65,1.91,24,.95,34,NAVY,True)
    text(slide,str(num),24.1,13.89,1.8,.52,24,GRAY,align=PP_ALIGN.RIGHT)
    return slide


def strip(slide,a,b):
    box(slide,1.1,3.3,24.4,1.13,LIGHT,None,True)
    text(slide,a,1.38,3.43,23.84,.47,24,NAVY,True)
    text(slide,b,1.38,3.98,23.84,.42,22,GRAY)


def logaxis(ch,minimum=.1,maximum=10000):
    axis=ch.value_axis
    axis.minimum_scale=minimum
    axis.maximum_scale=maximum
    scaling=axis._element.find('{http://schemas.openxmlformats.org/drawingml/2006/chart}scaling')
    log=OxmlElement('c:logBase');log.set('val','10');scaling.insert(0,log)
    major=axis._element.find('{http://schemas.openxmlformats.org/drawingml/2006/chart}majorUnit')
    if major is not None: axis._element.remove(major)
    axis.crosses=XL_AXIS_CROSSES.MINIMUM
    axis.tick_labels.number_format='0' if minimum>=1 else '0.0'
    axis.tick_labels.number_format_is_linked=False


def reference_line(ch):
    """Convert the last, constant series to a dashed line on the shared axes."""
    area=ch._chartSpace.chart.plotArea
    bar=area.find('{http://schemas.openxmlformats.org/drawingml/2006/chart}barChart')
    ser=bar.findall('{http://schemas.openxmlformats.org/drawingml/2006/chart}ser')[-1]
    bar.remove(ser)
    lineplot=OxmlElement('c:lineChart')
    grouping=OxmlElement('c:grouping');grouping.set('val','standard');lineplot.append(grouping)
    lineplot.append(ser)
    for ax in bar.findall('{http://schemas.openxmlformats.org/drawingml/2006/chart}axId'):
        lineplot.append(deepcopy(ax))
    area.insert(list(area).index(bar)+1,lineplot)
    last=ch.series[-1]
    last.format.line.color.rgb=__import__('pptx').dml.color.RGBColor.from_string(GRAY)
    last.format.line.width=Pt(1.8)
    last.format.line.dash_style=MSO_LINE_DASH_STYLE.DASH
    last.marker.style=XL_MARKER_STYLE.NONE


def conclusion(slide,value):
    box(slide,1.1,13.0,24.4,.83,LIGHT,None,True)
    text(slide,value,1.42,13.17,23.76,.58,29,NAVY,True)


def raw_metrics():
    rows=[]
    groups=[('internal_zy_c1','core',[8,16,18,19,*range(27,53)]),
            ('internal_zy_c1','external',[4,10,11,12,13,14,15,25]),
            ('internal_zy_c1','oblique',[26,54,55,56,*range(61,67)]),
            ('stt_px','external',[10,11,12,25])]
    for model,group,cases in groups:
        for case in cases:
            path=next((ROOT/'results/femap_deformation'/model).glob(f'{case:02d}_*/los_angles.csv'))
            data=pd.read_csv(path)
            rows.append(dict(model=model,group=group,case=case,samples=len(data),
                             **{axis:float(np.sqrt(np.mean(data[f'far_field_los_angle_{axis}_urad']**2)))
                                for axis in ('x','y')}))
    frame=pd.DataFrame(rows)
    frame.to_csv(HERE/'raw_los_baselines.csv',index=False)
    return frame


def main():
    if STATE.exists():
        state=json.loads(STATE.read_text(encoding='utf-8'))
        original=Path(state['backup']).read_bytes()
    else:
        original=TARGET.read_bytes()
        backup=HERE/f'before_effect_results_{datetime.now():%Y%m%d_%H%M%S}.pptx'
        backup.write_bytes(original)
        state={'backup':str(backup),'source_sha256':sha256(original).hexdigest()}
        STATE.write_text(json.dumps(state,indent=2),encoding='utf-8')
    prs=Presentation(BytesIO(original))
    original_names={id(p):str(p.partname).lstrip('/') for p in prs.part.package.iter_parts()}
    original_ids=list(prs.slides._sldIdLst)
    results=list(prs.slides)[6:9]
    assert '対向面配置' in results[0].shapes[0].text
    assert '学習外条件' in results[1].shapes[0].text
    assert '隣接面配置' in results[2].shapes[0].text
    raw=raw_metrics()
    core_raw=raw.loc[raw.group.eq('core'),'y'].median()
    direct_raw=raw.loc[raw.model.eq('internal_zy_c1') & raw.group.eq('external'),'y'].median()
    oblique_raw=raw.loc[raw.group.eq('oblique'),'y'].median()
    adjacent_raw=raw.loc[raw.model.eq('stt_px'),['x','y']].mean()
    d=RESULTS/'internal_zy_c1_heat_campaign'
    coef=pd.read_csv(d/'oblique_zero_b0_coefficients.csv')
    coef=coef.loc[coef.model.eq('zero_b0_pz_gradient')].set_index('term').value
    loo=pd.read_csv(d/'both_axes_direct_metrics.csv')
    core_after=loo.loc[loo.axis.eq('y') & loo.sun.isin(['PY','MY']),'rmse_urad'].median()
    oblique=pd.read_csv(d/'oblique_zero_b0_metrics.csv')
    oblique_after=oblique.loc[oblique.model.eq('zero_b0_pz_gradient'),'rmse_urad'].median()
    adj=pd.read_csv(RESULTS/'stt_px_mount_gradients/holdout_metrics.csv')
    adj=adj.loc[adj.model.eq('both_zero_b0') & adj.evaluation.eq('boundary_holdout')]
    adjacent_after=adj.groupby('axis').rmse_urad.mean()
    assert round(core_raw,2)==1130.86 and round(core_after,2)==2.78
    assert round(oblique_raw,2)==1145.80 and round(oblique_after,2)==3.37
    assert round(adjacent_after['x'],2)==1.04 and round(adjacent_after['y'],2)==2.63

    # New identification slide before any results, with all ten example coefficients.
    method=frame(prs,'複数条件の時系列をまとめ、条件間で共通の係数を求める','係数の同定方法',7)
    strip(method,'内部構造・機器追加モデルの θy：温度項3個＋発熱項7個＝10係数を同時に推定',
          '温度・発熱状態を入力、同じ条件・時刻のFEMのLOSを教師として線形最小二乗で同定する')
    text(method,'① 学習条件の全時系列を縦に並べる',1.1,4.95,13.4,.65,29,NAVY,True)
    box(method,1.1,5.84,13.1,1.75,LIGHT,None,True)
    text(method,'30条件 × 301時刻 ＝ 9,030行',1.48,6.12,12.34,.65,34,BLUE,True)
    text(method,'1行：ΔTy・Ry・ΔTm・7機器のON/OFF → FEMのθy',1.48,6.97,12.34,.5,23,GRAY)
    text(method,'② 10個の係数をまとめて最小二乗で求める',1.1,8.03,13.4,.65,28,NAVY,True)
    eq(method,[('β̂ = arg min',False,NAVY),('β',True,NAVY),(' ‖Xβ − y',False,NAVY),
               ('FEM',True,NAVY),('‖²',False,NAVY)],1.48,8.94,12.34,.8,35)
    text(method,'β = (a, c, d, k₁, …, k₇)',1.48,9.88,12.34,.55,28,BLUE)
    text(method,'③ 評価条件のLOSを使わず予測する',1.1,10.82,13.4,.65,28,NAVY,True)
    text(method,'条件除外：29条件で同定 → 外した1条件を予測\n学習外評価：30条件で同定・固定 → 別条件を予測',
         1.48,11.67,12.34,1.1,23)
    text(method,'係数の例：全30条件で同定した値',15.1,4.95,10.4,.65,28,NAVY,True)
    table=[('外板間温度差','a',coef['a'],'µrad/K'),('内部リブ温度','c',coef['c'],'µrad/K'),
           ('取付面内温度差','d',coef['d_PZ_y'],'µrad/K'),('推進系','k₁',coef['k_PROP'],'µrad'),
           ('電源制御器','k₂',coef['k_PCDU'],'µrad'),('電池','k₃',coef['k_BAT'],'µrad'),
           ('計算機','k₄',coef['k_OBC'],'µrad'),('送信機','k₅',coef['k_TX'],'µrad'),
           ('ホイール','k₆',coef['k_RW'],'µrad'),('ジャイロ','k₇',coef['k_GYRO'],'µrad')]
    for j,(name,symbol,value,unit) in enumerate(table):
        yy=5.83+j*.61
        box(method,15.1,yy,10.4,.59,LIGHT if j%2==0 else WHITE,None)
        col=BLUE if j==0 else PURPLE if j==1 else TEAL if j==2 else NAVY
        text(method,name,15.28,yy+.07,4.0,.44,23,col)
        text(method,symbol,19.4,yy+.07,1.1,.44,23,col,True)
        text(method,f'{value:+.2f}',20.6,yy+.07,2.25,.44,24,col,True,align=PP_ALIGN.RIGHT)
        text(method,unit,23.05,yy+.07,2.3,.44,21,GRAY)
    conclusion(method,'同じ構成・出力軸の条件間で係数を共有する。評価条件の初期LOSは入力しない。')
    text(method,'表は全30条件での係数例。条件除外評価では各回で係数を再推定する。構成・出力軸ごとに別々に同定。',
         1.1,14.12,22,.45,19,GRAY)
    notes(method,'出典：12/13研究ノート「係数の推定方法」、oblique_zero_b0_coefficients.csvのzero_b0_pz_gradient。\n'
          '30条件はPY/MY直射の08,16,18,19,27–52、1条件301時刻。目的変数は遠方場θyのFEM値。係数10個を一括OLS、切片ゼロ。\n'
          '表の全30条件の係数と、1条件除外時に29条件で求め直す係数は区別する。学習外条件では全30条件で同定した係数を固定する。\n'
          '隣接面配置はリブ温度項を使わず、外板と両取付面の温度差・2機器の発熱状態から軸ごとに係数を再同定する。')

    # Result 1: raw thermal pointing magnitude vs cross-validated prediction residual.
    s=frame(prs,'対向面配置では、予測値を差し引くと残差が数µradになる','結果①：予測の効果と係数の役割',8,results[0])
    strip(s,'対象：内部構造・機器追加モデル ／ θy ／ PY・MY直射30条件',
          '1条件ずつ除外して予測。各条件のRMS・RMSEを求め、その中央値を比較する')
    for x,w,label,value,col,small in [(1.1,11.55,'予測補正なし',core_raw,GRAY,'FEMのLOSをそのまま残したRMS'),
                                    (13.95,11.55,'予測値を差し引いた残差',core_after,TEAL,'条件除外予測の残差RMSE')]:
        box(s,x,4.98,w,2.62,LIGHT,None,True)
        text(s,label,x+.4,5.25,w-.8,.6,28,col,True)
        text(s,f'{value:,.2f} µrad',x+.4,6.04,w-.8,.95,46,col,True)
        text(s,small,x+.4,7.06,w-.8,.4,21,GRAY)
    line(s,12.85,6.28,13.6,6.28,BLUE,3,True)
    text(s,'内部リブ温度項の役割を調べる比較（同じ4条件で同定）',1.1,8.14,24.4,.6,28,NAVY,True)
    headers=[('構造',1.35,8.1),('温度入力',9.7,7.9),('a [µrad/K]',18.0,3.5),('c [µrad/K]',22.0,3.25)]
    box(s,1.1,9.0,24.4,.58,LIGHT,None)
    for label,x,w in headers: text(s,label,x,9.08,w,.44,22,NAVY,True)
    compare=[('内部リブなし（隔壁あり）','外板間温度差のみ','−30.35','—'),
             ('内部リブ・機器追加','外板間温度差のみ','−28.41','—'),
             ('内部リブ・機器追加','外板間温度差 ＋ リブ温度','−29.03','−11.25')]
    for j,row in enumerate(compare):
        yy=9.74+j*.71
        for value,(_,x,w) in zip(row,headers):
            text(s,value,x,yy,w,.55,25,BLUE if j==2 else NAVY,j==2)
    conclusion(s,'リブの温度状態を cRy で表すと、外板感度 a はリブなしの値に近づく。')
    text(s,'表は4条件で温度項の役割を調べた比較で、最終式とは入力・学習条件が異なる。係数が同一になるという主張ではない。',
         1.1,14.12,22,.45,18,GRAY)
    notes(s,f'補正前は予測値0としたFEMのLOS RMS。30条件の各301時刻でRMSを計算し中央値={core_raw}µrad。補正後はsameケース集合で1条件を外して予測したRMSE中央値={core_after}。いずれもθyのみ、非熱誤差は含めない。\n'
          '係数比較は12/10ノート「Yリブの有無による係数aの比較」の同じ4条件04/05/08/09。リブなしはinternal_zでXY隔壁はある。全内部パネルなしのモデルではない。\n'
          '外板のみa=-30.35（リブなし）、-28.41（リブと追加機器）。Ry追加後a=-29.03,c=-11.25。最終式の30条件・取付面温度差ありのa=-25.65とは別の比較。\n'
          'Ry定義の外板補間の重みによりaも変わり得るため、係数の近さだけからリブの物理寄与が完全に分離されたとは結論しない。\n'
          '出典：raw_los_baselines.csv、both_axes_direct_metrics.csv、261210_内部パネルによる熱LOS振れ幅の減少.md、261213_取付面温度差を用いた切片なし熱LOS予測の一般化.md。')

    # Result 2: apply one frozen coefficient vector to independent conditions.
    s=frame(prs,'直射で決めた係数でも、学習外条件の残差を数µradに抑えられた','結果②：同じ係数の学習外条件への適用',9,results[1])
    strip(s,'対象：内部構造・機器追加モデル ／ θy ／ 学習はPY・MY直射30条件',
          '学習条件だけで決めた係数を固定し、別の軌道・被覆・発熱条件や斜め入射に適用する')
    text(s,'補正前のRMSと、予測値差引き後のRMSEの中央値 [µrad]',1.1,4.88,15.8,.6,25,NAVY,True)
    ch=chart(s,1.1,5.67,15.55,6.35,['直射・学習外8条件','斜め入射・学習外10条件'],
             [('予測補正なし',[direct_raw,oblique_raw]),('予測値の差引き後',[3.55,oblique_after])],
             10000,10,colors=('9EABB6',TEAL),legend=True,labels=True,labelsize=27,ticksize=23)
    logaxis(ch,1,10000)
    box(s,17.3,4.98,8.2,7.2,LIGHT,None,True)
    text(s,'直射・学習外8条件',17.7,5.36,7.4,.6,28,NAVY,True)
    text(s,f'{direct_raw:.2f} → 3.55',17.7,6.2,7.4,.85,35,BLUE,True)
    text(s,'軌道・被覆・発熱条件を変更',17.7,7.25,7.4,.55,23,GRAY)
    line(s,17.7,8.1,25.1,8.1,BORDER,1.3)
    text(s,'斜め入射・学習外10条件',17.7,8.5,7.4,.6,27,NAVY,True)
    text(s,f'{oblique_raw:,.2f} → {oblique_after:.2f}',17.7,9.37,7.4,.85,34,TEAL,True)
    text(s,'どちらも係数の再調整なし',17.7,10.45,7.4,.55,24,TEAL,True)
    text(s,'縦軸は対数目盛',1.1,12.22,15.5,.4,21,GRAY)
    conclusion(s,'学習した直射条件だけでなく、別の条件でも同じ係数で予測できた。')
    text(s,'θyの評価。斜め入射はPX–PYの1照射角。評価条件のLOSや初期LOSは係数の同定に使わない。',
         1.1,14.12,22,.45,19,GRAY)
    notes(s,f'予測補正なしは各評価ケースのFEM LOS RMS、予測値差引き後は各評価ケースの残差RMSE。各集合内でケースの中央値をとる。\n'
          f'独立直射8条件は04/10/11/12/13/14/15/25でMY直射、raw中央値={direct_raw}、予測RMSE中央値3.55（12/13ノート）。\n'
          f'斜め10条件26/54–56/61–66はraw中央値={oblique_raw}、予測RMSE中央値={oblique_after}。\n'
          '予測式は30直射条件で学習した切片なしPZ面内温度差モデル。教師データ・切片の再調整に評価条件は使わない。\n'
          '主張はθyと確認した照射角の範囲。θxの追加特徴量の検討や別照射角への一般化は本図の成果に含めない。\n'
          '出典：FEM los_angles.csv、oblique_zero_b0_metrics.csv、12/13研究ノート。グラフは対数目盛を明示。')

    # Result 3: show both axes honestly, including the already-small raw x axis.
    s=frame(prs,'隣接面配置でも、構成に合わせて同定すれば両軸の残差を低減できた','結果③：異なる衛星構成への適用',10,results[2])
    strip(s,'対象：STT隣接面配置モデル ／ θx・θy ／ 軌道・被覆が異なる学習外4条件',
          '13条件で係数を同定し、まとめて外した4条件へ適用。各ケースのRMS・RMSEを4条件で平均する')
    box(s,1.1,4.98,8.45,7.25,LIGHT,None,True)
    text(s,'補正前 → 予測値の差引き後',1.5,5.35,7.65,.6,27,NAVY,True)
    text(s,'θx',1.5,6.36,7.65,.6,30,BLUE,True)
    text(s,f'{adjacent_raw["x"]:.2f} → {adjacent_after["x"]:.2f} µrad',1.5,7.1,7.65,.75,34,BLUE,True)
    text(s,'θy',1.5,8.08,7.65,.6,30,TEAL,True)
    text(s,f'{adjacent_raw["y"]:.2f} → {adjacent_after["y"]:.2f} µrad',1.5,8.82,7.65,.75,34,TEAL,True)
    line(s,1.5,9.94,9.15,9.94,BORDER,1.3)
    text(s,'外板＋両取付面の温度差\n＋2機器の発熱状態',1.5,10.34,7.65,1.2,25,NAVY)
    text(s,'係数はこの構成で同定する',1.5,11.69,7.65,.5,23,BLUE,True)
    text(s,'4条件の平均RMS・平均RMSE [µrad]',10.3,4.88,15.2,.6,26,NAVY,True)
    ch=chart(s,10.2,5.67,15.3,6.35,['θx','θy'],
             [('予測補正なし',adjacent_raw[['x','y']]),('予測値の差引き後',adjacent_after[['x','y']])],
             1000,10,colors=('9EABB6',TEAL),legend=True,labels=True,labelsize=27,ticksize=27)
    logaxis(ch,.1,1000)
    text(s,'縦軸は対数目盛',10.3,12.22,15.2,.4,21,GRAY)
    conclusion(s,'温度特徴量を選んで共通係数を求める考え方は、隣接面配置にも適用できた。')
    text(s,'4条件はすべてMY直射。対向面の係数を流用した結果ではない。STT取付面への直射は評価対象外。',
         1.1,14.12,22,.45,19,GRAY)
    notes(s,f'隣接面モデルstt_px、内部パネルなし、PCDU/PROPあり。MX/PY/MY直射17条件から10/11/12/25をまとめて外して13条件で両軸を別々に同定。\n'
          f'外した4条件はMY直射。各ケースの生FEM LOS RMSを平均：x={adjacent_raw["x"]},y={adjacent_raw["y"]}。同じ4条件の予測RMSEを平均：x={adjacent_after["x"]},y={adjacent_after["y"]}。\n'
          'Case10は302時刻、他は301時刻。時系列サンプルを一括して平均したRMSEではない。\n'
          'xは補正前から小さいため、両軸一律に数百µradが除去されたとは主張しない。予測と係数の有効範囲を評価条件に限定する。\n'
          '出典：stt_px各ケースのlos_angles.csv、stt_px_mount_gradients/holdout_metrics.csvおよびsummary.csv。')

    # Sensor count: retain all tried configurations, including non-monotonic cases.
    sensor=frame(prs,'温度計の点数と配置を変えると、予測精度はどう変わるか','温度計の配置と予測精度',11)
    strip(sensor,'縦軸：ケース別RMSEの最大値 [µrad] ／ 横軸：温度計の点数と追加位置',
          '測点構成ごとに係数を同定し直して比較。破線の10 µradは点数を比較するための目安')
    text(sensor,'内部構造・機器追加モデル',1.1,4.92,14.65,.6,28,NAVY,True)
    text(sensor,'直射42条件（1条件除外）＋斜め10条件（学習外）',1.1,5.62,14.65,.5,21,GRAY)
    sensor_rows=[(5,'外板＋リブ',16.20,11.74,8.41,8.66),
                 (7,'STT面 x',9.65,11.74,8.78,8.67),(7,'STT面 y',16.06,4.72,8.15,4.09),
                 (9,'STT面 xy',9.34,4.70,8.56,4.09),(9,'LCT面 xy',7.56,5.32,8.09,4.27),
                 (13,'両面 xy',7.54,4.49,11.06,4.02)]
    cat=[f'{n}点\n{label}' for n,label,*_ in sensor_rows]
    sx=[max(row[2],row[4]) for row in sensor_rows]
    sy=[max(row[3],row[5]) for row in sensor_rows]
    ch=chart(sensor,1.05,6.28,14.8,5.8,cat,[('θx',sx),('θy',sy),('10 µrad',[10]*6)],
             20,5,colors=(BLUE,TEAL,GRAY),legend=True,labels=True,labelsize=20,ticksize=18)
    reference_line(ch)
    text(sensor,'STT隣接面配置モデル',16.65,4.92,8.85,.6,28,NAVY,True)
    text(sensor,'MX・PY・MY直射の17条件',16.65,5.62,8.85,.5,21,GRAY)
    adj_sensor=[(6,'外板',4.51,8.19),(10,'＋STT面',2.83,5.41),
                (10,'＋LCT面',4.50,4.86),(14,'＋両面',2.29,3.76)]
    ch=chart(sensor,16.4,6.28,9.1,5.8,[f'{n}点\n{label}' for n,label,*_ in adj_sensor],
             [('θx',[r[2] for r in adj_sensor]),('θy',[r[3] for r in adj_sensor]),('10 µrad',[10]*4)],
             12,2,colors=(BLUE,TEAL,GRAY),legend=True,labels=True,labelsize=19,ticksize=18)
    reference_line(ch)
    box(sensor,1.1,12.58,14.65,1.15,LIGHT,None,True)
    text(sensor,'片側の取付面を含む9点で、両軸10 µrad以下',1.4,12.85,14.05,.65,27,BLUE,True)
    box(sensor,16.65,12.58,8.85,1.15,LIGHT,None,True)
    text(sensor,'外板6点で両軸10 µrad以下',16.95,12.85,8.25,.65,25,TEAL,True)
    text(sensor,'この評価集合内のケース別RMSE。瞬時誤差の上限や、必要最小点数を保証する結果ではない。',
         1.1,14.12,22,.45,19,GRAY)
    pd.DataFrame(sensor_rows,columns=['points','configuration','direct_x','direct_y','oblique_x','oblique_y']).to_csv(HERE/'sensor_count_opposing.csv',index=False)
    pd.DataFrame(adj_sensor,columns=['points','configuration','max_rmse_x','max_rmse_y']).to_csv(HERE/'sensor_count_adjacent.csv',index=False)
    notes(sensor,'元データは12/13研究ノート「温度計の点数と予測精度」。すべて切片ゼロ、測点構成ごとに軸別最小二乗で係数を同定し直した。\n'
          '左は直射42条件のケース除外評価とPX–PY斜め10条件の固定係数評価。各系列のケース別RMSE最大を求め、直射・斜めの大きい方をプロット。\n'
          '左の基準5点=PX/MX/PY/MY外板中央4点＋Yリブ中央1点。片面xy差分の4点を追加すると9点。PZはSTT面、MZはLCT面。13点ではθx最大11.06µradになり、点数を増やせば単調改善するとは示していない。\n'
          '右はMX/PY/MYの17ケース。Case10/11/12/25の4条件は学習外、それ以外13条件はケース除外で評価。6点は6外板中央、各取付面の4点追加で10、両面追加で14点。\n'
          '両モデルで評価集合・式は異なるため、点数だけで配置の優劣を比較しない。左の軌道・被覆違い8条件や別斜め角はこの評価に含めない。\n'
          '10µradは比較用目安であり実機要求値として設定した値ではない。最大瞬時誤差ではなくケース別RMSEの最大。\n'
          '出典：docs/research_notes/261213_取付面温度差を用いた切片なし熱LOS予測の一般化.md。転記したグラフ入力は_work/sensor_count_opposing.csv、sensor_count_adjacent.csv。')

    # Insert method before the results, sensor figure after the three results.
    added_ids=list(prs.slides._sldIdLst)[-2:]
    for el in list(prs.slides._sldIdLst): prs.slides._sldIdLst.remove(el)
    for el in original_ids[:6]+[added_ids[0]]+original_ids[6:9]+[added_ids[1]]+original_ids[9:]:
        prs.slides._sldIdLst.append(el)
    changed={'ppt/presentation.xml','ppt/_rels/presentation.xml.rels','[Content_Types].xml'}
    for sl in results:
        for part in (sl.part,sl.notes_slide.part):
            name=original_names[id(part)]
            changed.add(name)
            pp=Path(name)
            changed.add(str(pp.parent/'_rels'/(pp.name+'.rels')).replace('\\','/'))
    with ZipFile(BytesIO(original)) as z: occupied=set(z.namelist())
    allparts=list(prs.part.package.iter_parts())
    for part in allparts:
        if id(part) in original_names: part._partname=PackURI('/'+original_names[id(part)])
    for part in allparts:
        if id(part) not in original_names:
            name=str(part.partname).lstrip('/')
            if name in occupied:
                prefix,_,suffix=re.match(r'(.*?)(\d+)(\.[^/.]+)$',name).groups()
                n=1
                while f'{prefix}{n}{suffix}' in occupied: n+=1
                name=f'{prefix}{n}{suffix}'
            part._partname=PackURI('/'+name);occupied.add(name)
    buf=BytesIO();prs.save(buf);buf.seek(0)
    output=BytesIO()
    with ZipFile(BytesIO(original)) as source,ZipFile(buf) as generated:
        added=set(generated.namelist())-set(source.namelist())
        ct=etree.fromstring(source.read('[Content_Types].xml'))
        newct=etree.fromstring(generated.read('[Content_Types].xml'))
        keys={(e.tag,e.get('Extension') or e.get('PartName')) for e in ct}
        for e in newct:
            key=e.tag,e.get('Extension') or e.get('PartName')
            if key not in keys: ct.append(deepcopy(e));keys.add(key)
        ctbytes=etree.tostring(ct,encoding='UTF-8',xml_declaration=True,standalone=True)
        with ZipFile(output,'w',ZIP_DEFLATED) as out:
            for entry in source.infolist():
                blob=ctbytes if entry.filename=='[Content_Types].xml' else generated.read(entry.filename) if entry.filename in changed and entry.filename in generated.namelist() else source.read(entry.filename)
                out.writestr(entry,blob)
            for name in sorted(added): out.writestr(name,generated.read(name))
    candidate=HERE/'effect_results_candidate.pptx';candidate.write_bytes(output.getvalue())
    check=Presentation(candidate);old=Presentation(BytesIO(original))
    assert len(check.slides)==len(old.slides)+2
    for j in range(len(old.slides)):
        if j not in (6,7,8):
            k=j if j<6 else j+2
            assert etree.tostring(old.slides[j]._element)==etree.tostring(check.slides[k]._element),j
    with ZipFile(BytesIO(original)) as a,ZipFile(candidate) as b:
        modified={n for n in a.namelist() if a.read(n)!=b.read(n)}
        assert modified<=changed,modified-changed
        names=set(b.namelist())
        bad=[(n,r.get('Target')) for n in names if n.endswith('.rels') for r in etree.fromstring(b.read(n)) if r.get('TargetMode')!='External' and posixpath.normpath(posixpath.join(posixpath.dirname(posixpath.dirname(n)),r.get('Target'))).lstrip('/') not in names]
        assert not bad,bad
    state.update(candidate=str(candidate),modified=sorted(modified),added=sorted(added),
                 raw_core_median=float(core_raw),raw_direct_median=float(direct_raw),raw_oblique_median=float(oblique_raw),
                 raw_adjacent_mean=adjacent_raw.to_dict())
    STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
    preview=Presentation(candidate)
    for j,el in reversed(list(enumerate(list(preview.slides._sldIdLst)))):
        if j not in range(6,11): preview.slides._sldIdLst.remove(el);preview.part.drop_rel(el.rId)
    preview.save(HERE/'effect_results_preview.pptx')
    print('Candidate created:',candidate)
    print('Five pages: identification, three results, sensor counts. Total:',len(check.slides))
    print('User formula slides and all other slide contents preserved.')


if __name__=='__main__': main()
