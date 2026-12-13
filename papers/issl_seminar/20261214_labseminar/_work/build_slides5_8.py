"""Author slides 5–8 using saved research results; preserve all other slides."""
from pathlib import Path
from datetime import datetime
from io import BytesIO
from copy import deepcopy
from zipfile import ZipFile, ZIP_DEFLATED
from hashlib import sha256
import json
import numpy as np
import pandas as pd
from lxml import etree
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.chart.data import CategoryChartData
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from build_first4 import text, box, line, polygon, clear, notes, NAVY, BLUE, TEAL, ORANGE, INK, GRAY, LIGHT, BORDER, WHITE, PALE_ORANGE

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TARGET = HERE.parent / '20261214_labseminar_takamoto.pptx'
STATE = HERE / 'slides5_8_manifest.json'
RESULTS = ROOT / 'results/femap_deformation/comparisons'
PURPLE = '8968AC'
I = Inches


def page(prs, index, title, label):
    slide = prs.slides[index-1]
    clear(slide)
    for rel in slide.part.rels.values():
        if rel.reltype == RT.SLIDE_LAYOUT:
            rel._target = prs.slides[3].slide_layout.part
    slide._element.attrib.pop('showMasterSp', None)
    bg = slide._element.cSld.find('{http://schemas.openxmlformats.org/presentationml/2006/main}bg')
    if bg is not None:
        slide._element.cSld.remove(bg)
    text(slide, label, .6, .33, 20, .42, size=20, color=GRAY)
    text(slide, title, 1.65, 1.91, 24.0, .95, size=34, bold=True, color=NAVY)
    text(slide, f'{index} / 14', 23.2, 13.89, 2.7, .52, size=24,
         color=GRAY, align=PP_ALIGN.RIGHT)
    return slide


def conditions(slide, model, description):
    box(slide, 1.1, 3.3, 24.4, 1.13, LIGHT, None, True)
    text(slide, model, 1.38, 3.43, 23.84, .47, 24, NAVY, True)
    text(slide, description, 1.38, 3.98, 23.84, .42, 22, GRAY)


def dot(slide, x, y, color, radius=.09):
    sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, I(x-radius), I(y-radius), I(2*radius), I(2*radius))
    sh.fill.solid()
    sh.fill.fore_color.rgb = RGBColor.from_string(color)
    sh.line.fill.background()
    return sh


def chart(slide, x, y, w, h, categories, series, maximum, unit,
          colors=(BLUE, TEAL), legend=True, labels=False, decimals='0.00', labelsize=23, ticksize=21):
    data = CategoryChartData()
    data.categories = categories
    for name, values in series:
        data.add_series(name, [float(v) for v in values])
    ch = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,
                                I(x), I(y), I(w), I(h), data).chart
    ch.has_title = False
    ch.has_legend = legend
    ch.font.name = 'Meiryo'
    ch.font.size = Pt(22)
    if legend:
        ch.legend.position = XL_LEGEND_POSITION.TOP
        ch.legend.include_in_layout = False
        ch.legend.font.name = 'Meiryo'
        ch.legend.font.size = Pt(22)
    plot = ch.plots[0]
    plot.gap_width = 70
    plot.overlap = 0
    for i, ser in enumerate(ch.series):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = RGBColor.from_string(colors[i % len(colors)])
        ser.format.line.fill.background()
    va = ch.value_axis
    va.minimum_scale = 0
    va.maximum_scale = maximum
    va.major_unit = unit
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = RGBColor.from_string('E0E7ED')
    va.major_gridlines.format.line.width = Pt(.7)
    va.tick_labels.font.name = 'Arial'
    va.tick_labels.font.size = Pt(22)
    va.tick_labels.font.color.rgb = RGBColor.from_string(GRAY)
    va.has_title = False
    va.format.line.fill.background()
    ca = ch.category_axis
    ca.tick_labels.font.name = 'Meiryo'
    ca.tick_labels.font.size = Pt(ticksize)
    ca.tick_labels.font.color.rgb = RGBColor.from_string(INK)
    ca.format.line.color.rgb = RGBColor.from_string(BORDER)
    if labels:
        plot.has_data_labels = True
        dl = plot.data_labels
        dl.position = XL_LABEL_POSITION.OUTSIDE_END
        dl.number_format = decimals
        dl.font.name = 'Arial'
        dl.font.size = Pt(labelsize)
        dl.font.bold = True
        dl.font.color.rgb = RGBColor.from_string(NAVY)
    return ch


def mathline(slide, x, y, w, h):
    sh = text(slide, '', x, y, w, h, 36, NAVY)
    tf = sh.text_frame
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    # True editable subscript runs, with explicit units in the definitions.
    for value, sub, color in [
        ('θ̂',False,NAVY), ('y',True,NAVY), (' = a ΔT',False,BLUE), ('y',True,BLUE),
        (' + c R',False,PURPLE), ('y',True,PURPLE), (' + d ΔT',False,TEAL), ('m',True,TEAL),
        (' + Σ',False,GRAY), ('j',True,GRAY), (' k',False,GRAY), ('j',True,GRAY),
        (' I',False,GRAY), ('j',True,GRAY), ('     （b₀ = 0）',False,GRAY)]:
        r = p.add_run()
        r.text = value
        r.font.name = 'Cambria Math'
        r.font.size = Pt(27 if sub else 36)
        r.font.color.rgb = RGBColor.from_string(color)
        if sub:
            r._r.get_or_add_rPr().set('baseline', '-25000')
    return sh


def main():
    if STATE.exists():
        state = json.loads(STATE.read_text(encoding='utf-8'))
        original = Path(state['backup']).read_bytes()
    else:
        original = TARGET.read_bytes()
        backup = HERE / f'before_slides5_8_{datetime.now():%Y%m%d_%H%M%S}.pptx'
        backup.write_bytes(original)
        state = {'backup': str(backup), 'source_sha256': sha256(original).hexdigest()}
        STATE.write_text(json.dumps(state, indent=2), encoding='utf-8')
    prs = Presentation(BytesIO(original))
    oblique = pd.read_csv(RESULTS/'internal_zy_c1_heat_campaign/oblique_zero_b0_metrics.csv')
    adjacent = pd.read_csv(RESULTS/'stt_px_mount_gradients/holdout_metrics.csv')
    summary = pd.read_csv(RESULTS/'stt_px_mount_gradients/summary.csv')
    direct = pd.read_csv(RESULTS/'internal_zy_c1_heat_campaign/both_axes_direct_metrics.csv')
    after_loo = direct.loc[direct.axis.eq('y') & direct.sun.isin(['PY','MY']), 'rmse_urad']
    assert len(after_loo) == 30 and round(after_loo.median(), 2) == 2.78
    before = oblique.loc[oblique.model.eq('zero_b0')].set_index('case').sort_index()
    after = oblique.loc[oblique.model.eq('zero_b0_pz_gradient')].set_index('case').sort_index()
    assert round(before.rmse_urad.median(), 2) == 7.82
    assert round(after.rmse_urad.median(), 2) == 3.37
    assert (after.rmse_urad < before.rmse_urad).all()
    adj = adjacent.loc[adjacent.model.eq('both_zero_b0') & adjacent.evaluation.eq('boundary_holdout')]
    assert len(adj) == 8
    assert round(adj.loc[adj.axis.eq('x'),'rmse_urad'].mean(),2) == 1.04
    assert round(adj.loc[adj.axis.eq('y'),'rmse_urad'].mean(),2) == 2.63

    # 5. Explain the need and the temperature features before presenting results.
    s = page(prs, 5, '取付面内の温度差を加え、太陽面別の切片に頼らず予測する', '温度からの熱変形予測')
    box(s, 1.1, 3.35, 11.45, 1.52, LIGHT, None, True)
    text(s, '従来のモデル', 1.4, 3.55, 10.85, .5, 25, GRAY, True)
    text(s, '外板間温度差 ＋ 太陽面別の切片 ＋ 発熱項', 1.4, 4.16, 10.85, .55, 26)
    line(s, 12.72, 4.11, 13.5, 4.11, BLUE, 2.5, True)
    box(s, 13.7, 3.35, 11.8, 1.52, LIGHT, BLUE, True)
    text(s, '今回：温度分布の情報を増やす', 14.0, 3.55, 11.2, .5, 25, BLUE, True)
    text(s, '取付面内温度差を追加し、太陽面別切片をゼロに', 14.0, 4.16, 11.2, .55, 25, NAVY)

    # A diagram shows a +Y/-Y side section and the mount plane schematically.
    text(s, '① 外板間の温度差', 1.5, 5.35, 10.7, .65, 28, BLUE, True)
    x, y, w, h = 3.1, 7.1, 5.0, 2.7
    polygon(s, [(x,y),(x+.9,y-.65),(x+w+.9,y-.65),(x+w,y)], 'E2ECF3', BLUE)
    box(s,x,y,w,h,LIGHT,BLUE)
    polygon(s,[(x+w,y),(x+w+.9,y-.65),(x+w+.9,y+h-.65),(x+w,y+h)], 'E2ECF3',BLUE)
    box(s,4.95,6.03,1.25,.52,BLUE,BLUE)
    text(s,'STT',4.7,5.55,1.75,.48,22,BLUE,True,align=PP_ALIGN.CENTER)
    for px in (x,x+w):
        dot(s,px,8.53,BLUE,.11)
    line(s,x+.16,8.53,x+w-.16,8.53,BLUE,2,False,True)
    text(s,'T−',1.95,8.2,1.0,.55,27,BLUE)
    text(s,'T＋',8.35,8.2,1.3,.55,27,BLUE)
    text(s,'面中央どうし',4.05,9.05,3.2,.5,23,BLUE,False,align=PP_ALIGN.CENTER)
    for px in (4.1,7.6):
        dot(s,px,6.66,TEAL,.12)
    line(s,4.23,6.66,7.47,6.66,TEAL,3)
    text(s,'② 取付面内の2点',8.2,6.0,4.6,.6,27,TEAL,True)
    line(s,7.7,6.66,8.1,6.45,TEAL,1.5)
    text(s,'模式図：測点位置・寸法は簡略化',1.5,10.15,10.7,.5,19,GRAY)

    text(s,'外板間温度差 ΔTy',13.7,5.35,11.8,.65,29,BLUE,True)
    text(s,'向かい合う側面の中央温度差',13.7,6.1,11.8,.55,25,GRAY)
    text(s,'取付面内温度差 ΔTm',13.7,7.03,11.8,.65,29,TEAL,True)
    text(s,'同じSTT取付面内のy方向の温度差',13.7,7.78,11.8,.55,25,GRAY)
    text(s,'＋ リブ周辺の温度項 Ry・機器の発熱状態 Ij',13.7,8.75,11.8,.65,27,NAVY,True)
    text(s,'Ry：リブ中央温度 − 外板間の線形補間温度\nIj：機器ごとのON/OFF（1/0）',
         13.7,9.52,11.8,1.05,22,GRAY)

    box(s,1.1,11.18,24.4,1.58,LIGHT,None,True)
    text(s,'対向面配置の θy を例にした予測式',1.4,11.35,23.8,.5,23,BLUE,True)
    mathline(s,1.4,11.91,23.8,.75)
    text(s,'複数学習ケースの時系列をまとめ、構成・出力軸ごとに共通係数を最小二乗で推定する。',
         1.1,13.23,24.4,.65,26,NAVY)
    text(s,'両軸を独立に予測。太陽面別切片ゼロは、実機の取付け誤差ゼロを意味しない。',
         1.1,14.06,21.6,.5,20,GRAY)
    notes(s,'例示した式は内部構造・機器追加モデル（internal_zy_c1）の遠方場θy。ΔTmは元ノートのΔT_PZ,yに対応する。\n'
          '外板間温度差ΔTyはPY中央−MY中央。PZ面内ではx=0.30mでy=0.45m−0.15m。RyはYリブ中央と両外板の温度をリブ位置まで線形補間した値との差。\n'
          '学習全ケースの全時刻を縦に並べて最小二乗。30条件なら301×30=9030行。評価条件の初期LOSは入力しない。\n'
          'θxとθyの係数は独立に求め、構成ごとに温度特徴量・係数を選ぶ。リブのない隣接面モデルにRyを入れる意味ではない。\n'
          '熱予測式で太陽面別切片をゼロにすることと、実機の静的アライメント補正量をゼロとすることは異なる。\n'
          '出典：docs/research_notes/261213_取付面温度差を用いた切片なし熱LOS予測の一般化.md「係数の推定方法」「反対面配置で分かったこと」。')

    # 6. Median comparison: the before median is explicitly sourced to the note.
    s = page(prs,6,'取付面内温度差を加えると、対向面配置の予測誤差が下がる','対向面配置での検証')
    conditions(s,'対象：内部構造・機器追加モデル ／ 遠方場 θy',
               '±Y側面への直射30条件 ｜ 29条件で学習し、残り1条件を評価する操作を繰り返す')
    text(s,'ケース別RMSEの中央値 [µrad]',1.3,4.85,14.6,.6,27,NAVY,True)
    ch = chart(s,1.2,5.65,14.5,5.94,['取付面内温度差なし','STT取付面内温度差あり'],
               [('RMSE中央値',[9.60,float(after_loo.median())])],12,2,
               colors=(BLUE,),legend=False,labels=True,labelsize=31,ticksize=24)
    for point,col in zip(ch.series[0].points,('9EABB6',TEAL)):
        point.format.fill.solid()
        point.format.fill.fore_color.rgb=RGBColor.from_string(col)
    box(s,17.0,5.02,8.5,6.63,LIGHT,None,True)
    text(s,'比較条件をそろえる',17.45,5.5,7.6,.7,31,NAVY,True)
    text(s,'両式とも太陽面別切片はゼロ\n学習・評価の分割も共通',
         17.45,6.73,7.6,1.65,27)
    line(s,17.45,8.75,25.05,8.75,BORDER,1.3)
    text(s,'違いは\n取付面内温度差の有無',17.45,9.19,7.6,1.5,29,TEAL,True)
    box(s,1.1,12.28,24.4,.95,LIGHT,None,True)
    text(s,'取付面内の温度分布を加えることで、切片ゼロでも予測誤差を小さくできた。',
         1.42,12.5,23.76,.65,29,NAVY,True)
    text(s,'外板間温度差・リブ温度項・7機器の発熱項は共通。各条件は3周・301時刻。',
         1.1,13.83,21.7,.55,21,GRAY)
    notes(s,'中央値9.60→2.78µradは12/13ノートの「反対面配置で分かったこと」にある、両式とも切片ゼロの比較。\n'
          '追加前：ΔTy、Ry、7機器の発熱フラグ。追加後：それらにPZ面内y方向温度差を追加。\n'
          'PY/MY直射30条件、1条件の全301時刻を外して29条件で再推定するケース除外評価。時刻をランダム分割しない。\n'
          '追加後の中央値2.7764462334838362はresults/femap_deformation/comparisons/internal_zy_c1_heat_campaign/both_axes_direct_metrics.csvのaxis=yかつsun=PY/MYの30行でも確認。追加前9.60の根拠は研究ノートの集計表。\n'
          '図は中央値2値の比較であり、時系列や全条件での個別改善を示した図ではない。\n'
          '出典：docs/research_notes/261213_取付面温度差を用いた切片なし熱LOS予測の一般化.md。')

    # 7. All ten oblique metrics are saved; do not substitute older time-series fits.
    s = page(prs,7,'対向面の予測式を、学習していない照射条件へ適用する','学習外条件への適用')
    conditions(s,'対象：内部構造・機器追加モデル ／ 遠方場 θy',
               '学習：±Y側面への直射30条件 ｜ 評価：2側面への斜め入射10条件（発熱状態を変更）')
    text(s,'斜め入射10条件のケース別RMSE [µrad]',1.3,4.78,15.0,.6,27,NAVY,True)
    categories=['全ON','電源・推進\nOFF','電源\nOFF','推進\nOFF','電池\nOFF',
                '計算機\nOFF','送信機\nOFF','ホイール\nOFF','ジャイロ\nOFF','追加5機器\nOFF']
    chart(s,1.15,5.48,15.45,6.5,categories,
          [('取付面内温度差なし',before.rmse_urad),('取付面内温度差あり',after.rmse_urad)],
          10,2,colors=('9EABB6',TEAL),legend=True,labels=False,ticksize=17)
    box(s,17.25,4.9,8.25,6.92,LIGHT,None,True)
    text(s,'斜め入射10条件の中央値',17.65,5.25,7.45,.6,27,NAVY,True)
    text(s,'7.82 → 3.37',17.65,6.15,7.45,.9,43,TEAL,True)
    text(s,'µrad ／ 全10条件でRMSEが低下',17.65,7.27,7.45,.6,24,TEAL)
    line(s,17.65,8.19,25.1,8.19,BORDER,1.3)
    text(s,'学習外の直射8条件でも',17.65,8.55,7.45,.6,27,NAVY,True)
    text(s,'中央値 3.55 µrad',17.65,9.43,7.45,.8,35,BLUE,True)
    text(s,'軌道・被覆・発熱条件の違いを評価',17.65,10.55,7.45,.6,23,GRAY)
    box(s,1.1,12.47,24.4,1.0,PALE_ORANGE,None,True)
    text(s,'θxには平均のずれが残る。温度項を追加した試行は、別の照射角での評価が必要。',
         1.42,12.71,23.76,.62,27,ORANGE)
    text(s,'両式とも太陽面別切片はゼロ。斜め入射のデータや初期LOSによる係数の再調整なし。',
         1.1,13.98,21.7,.5,20,GRAY)
    notes(s,'斜め入射はPX–PYの1種類の照射方向。Case 26,54,55,56,61,62,63,64,65,66の順に表示した。\n'
          '表示した機器はすべてONから対象機器だけをOFFにした条件。電源=PCDU、推進=PROP、追加5機器=BAT/OBC/TX/RW/GYRO。STT/LCTはON。\n'
          '学習はPY/MY直射30条件。両式ともb0=0、取付面温度差の追加有無を比較。saved metricsの全10行で改善し、中央値7.816532999779246→3.366620539666762µrad。\n'
          '学習外直射8条件の3.55µradは12/13ノートの表が根拠であり、斜め入射10条件と集計を混ぜない。\n'
          'θxは直射42条件で学習したX方向温度項の式で斜め入射中央値16.51、Y方向温度項も追加した試行で6.10µrad。ただし特徴量の選択にこの斜め10条件も参照したため別照射角での独立評価が残る。\n'
          '主図は保存済みのoblique_zero_b0_metrics.csvから作成。別の予測式の古い時系列を今回の予測曲線として流用しない。\n'
          '出典：results/femap_deformation/comparisons/internal_zy_c1_heat_campaign/oblique_zero_b0_metrics.csv、12/13研究ノート。')

    # 8. Independent four-case holdout, with a different structure's coefficients.
    s = page(prs,8,'隣接面配置でも、太陽面別の切片を使わず両軸を予測する','隣接面配置での検証')
    conditions(s,'対象：STT隣接面配置モデル ／ 遠方場 θx・θy',
               '学習：側面3方向への直射13条件 ｜ 評価：軌道・被覆が異なる4条件をまとめて学習から除外')
    box(s,1.1,4.9,8.05,7.66,WHITE,BORDER,True)
    text(s,'STTとLCTの両取付面を測る',1.45,5.22,7.35,.6,27,NAVY,True)
    # Isometric sketch of the adjacent-face bus; native editable geometry.
    x,y,w,h=2.25,6.85,3.45,2.55
    polygon(s,[(x,y),(x+.8,y-.55),(x+w+.8,y-.55),(x+w,y)],'E2ECF3',BLUE)
    box(s,x,y,w,h,LIGHT,BLUE)
    polygon(s,[(x+w,y),(x+w+.8,y-.55),(x+w+.8,y+h-.55),(x+w,y+h)],'D3E2EE',BLUE)
    polygon(s,[(x+w+.2,y+.5),(x+w+.65,y+.2),(x+w+.65,y+.88),(x+w+.2,y+1.18)],BLUE,BLUE)
    text(s,'STT',6.65,7.0,1.6,.5,23,BLUE,True)
    box(s,3.4,9.4,1.15,.5,ORANGE,ORANGE)
    text(s,'LCT',3.2,10.0,1.6,.5,23,ORANGE,True,align=PP_ALIGN.CENTER)
    for px,py in [(6.03,6.97),(6.03,8.3),(5.85,7.6),(6.35,7.2),
                  (2.9,9.4),(5.1,9.4),(3.8,9.22),(4.15,9.8)]:
        dot(s,px,py,TEAL,.075)
    text(s,'● 取付面内の温度測点（模式図）',1.5,10.63,7.25,.5,20,TEAL)
    text(s,'外板間 ＋ 両取付面内の温度差\n＋ 機器の発熱状態',1.5,11.12,7.25,1.0,23,NAVY)
    text(s,'係数はこの構成で再同定する',1.5,12.12,7.25,.42,20,BLUE,True)

    means=adj.groupby('axis').rmse_urad.mean()
    text(s,'学習外4条件の平均RMSE',10.2,4.49,15.2,.38,20,NAVY,True)
    for bx,axis,col in [(10.1,'x',BLUE),(18.0,'y',TEAL)]:
        box(s,bx,4.9,7.5,1.5,LIGHT,None,True)
        text(s,f'θ{axis}',bx+.25,5.21,1.05,.65,31,col,True)
        text(s,f'{means[axis]:.2f} µrad',bx+1.5,5.14,5.65,.8,38,col,True)
    text(s,'各条件のRMSE [µrad]',10.2,6.58,15.2,.5,24,NAVY,True)
    cases=[10,11,12,25]
    values=[(f'θ{a}',adj.loc[adj.axis.eq(a)].set_index('case').loc[cases,'rmse_urad']) for a in ('x','y')]
    chart(s,10.0,7.12,15.5,5.11,['HOT条件','被覆変更①\n（黒色）','被覆変更②\n（アロジン）','別軌道\n（693 km）'],
          values,5,1,colors=(BLUE,TEAL),legend=True,labels=True,labelsize=23,ticksize=21)
    box(s,1.1,12.82,24.4,.85,PALE_ORANGE,None,True)
    text(s,'学習外4条件はすべて−Y側面への直射。STT取付面への直射は今回の評価対象外。',
         1.42,13.0,23.76,.6,26,ORANGE)
    text(s,'ケースごとのRMSEを4条件で平均した値。対向面モデルの係数を持ち越した結果ではない。',
         1.1,14.0,21.7,.5,20,GRAY)
    notes(s,'STT隣接面配置モデル=stt_px。STTはPX、LCTはMZ、内部パネルなし、内部機器PCDU/PROPあり。\n'
          '入力：外板中央のΔTx/ΔTy/ΔTz、STT取付面のy/z方向温度差、LCT取付面のx/y方向温度差、PROP/PCDU発熱比。b0=0、係数は軸ごとに独立推定。\n'
          'MX/PY/MY直射17条件のうちCase10/11/12/25をまとめて外し、残り13条件で学習。この4条件はいずれもMY直射。\n'
          '全学習候補17条件と学習13条件を混同しない。独立holdoutの平均RMSEはθx=1.0410275417557344、θy=2.634477790095596µrad。\n'
          'Case10は302時刻、他は301時刻。各ケースのRMSEを計算した後の単純平均であり、全サンプルをまとめたRMSEではない。\n'
          'STT/LCT取付中心を挟む2点差を各2方向に使用。図の位置・寸法は模式的で、両取付面の測点を表す。\n'
          'MX/PYの検証は学習候補内のケース除外まで。PX直射は今回の対象から除外。\n'
          '出典：results/femap_deformation/comparisons/stt_px_mount_gradients/holdout_metrics.csv、summary.csv、scripts/fit_stt_px_mount_gradients.py。')

    # Serialize only the modified slides/notes/relationships and newly needed chart parts.
    changed_parts={'[Content_Types].xml'}
    for slide in list(prs.slides)[4:8]:
        for part in (slide.part,slide.notes_slide.part):
            name=str(part.partname).lstrip('/')
            changed_parts.add(name)
            p=Path(name)
            changed_parts.add(str(p.parent/'_rels'/(p.name+'.rels')).replace('\\','/'))
    buf=BytesIO()
    prs.save(buf)
    buf.seek(0)
    output=BytesIO()
    with ZipFile(BytesIO(original)) as source,ZipFile(buf) as generated:
        new_parts=set(generated.namelist())-set(source.namelist())
        # Preserve old content types and add only the new declarations.
        oldct=etree.fromstring(source.read('[Content_Types].xml'))
        newct=etree.fromstring(generated.read('[Content_Types].xml'))
        keys={(e.tag,e.get('Extension') or e.get('PartName')) for e in oldct}
        for e in newct:
            key=(e.tag,e.get('Extension') or e.get('PartName'))
            if key not in keys:
                oldct.append(deepcopy(e))
                keys.add(key)
        mergedct=etree.tostring(oldct,xml_declaration=True,encoding='UTF-8',standalone=True)
        with ZipFile(output,'w',ZIP_DEFLATED) as out:
            for entry in source.infolist():
                if entry.filename=='[Content_Types].xml':
                    blob=mergedct
                elif entry.filename in changed_parts and entry.filename in generated.namelist():
                    blob=generated.read(entry.filename)
                else:
                    blob=source.read(entry.filename)
                out.writestr(entry,blob)
            for name in sorted(new_parts):
                out.writestr(name,generated.read(name))
    candidate=HERE/'slides5_8_candidate.pptx'
    candidate.write_bytes(output.getvalue())
    check=Presentation(candidate)
    assert len(check.slides)==25
    for index,slide in enumerate(list(check.slides)[4:8],5):
        for sh in slide.shapes:
            assert sh.left>=0 and sh.top>=0,(index,sh.name)
            assert sh.left+sh.width<=check.slide_width+I(.02),(index,sh.name)
            assert sh.top+sh.height<=check.slide_height+I(.02),(index,sh.name)
    for index in (0,1,2,3,*range(8,25)):
        name=str(prs.slides[index].part.partname).lstrip('/')
        with ZipFile(BytesIO(original)) as a,ZipFile(candidate) as b:
            assert a.read(name)==b.read(name),name
    with ZipFile(BytesIO(original)) as a,ZipFile(candidate) as b:
        modified=[n for n in a.namelist() if a.read(n)!=b.read(n)]
    state.update(candidate=str(candidate),modified=modified,added=sorted(new_parts),
                 chart_values={'median_before':9.60,'median_after':float(after_loo.median()),
                               'oblique_before':float(before.rmse_urad.median()),'oblique_after':float(after.rmse_urad.median()),
                               'adjacent_mean_x':float(means['x']),'adjacent_mean_y':float(means['y'])})
    STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
    preview=Presentation(candidate)
    for idx,el in reversed(list(enumerate(list(preview.slides._sldIdLst)))):
        if idx not in range(4,8):
            preview.slides._sldIdLst.remove(el)
            preview.part.drop_rel(el.rId)
    preview.save(HERE/'slides5_8_preview.pptx')
    print('Candidate:',candidate)
    print('Modified existing entries:',len(modified),'new parts:',len(new_parts))
    print('Slides 1–4 and 9–25 preserved byte for byte; all plotted CSV metrics checked.')


if __name__=='__main__':
    main()
