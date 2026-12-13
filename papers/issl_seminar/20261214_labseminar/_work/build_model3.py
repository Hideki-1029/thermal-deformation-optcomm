"""Expand old slide 5 into three equation-led slides; retain every other slide."""
from pathlib import Path
from datetime import datetime
from io import BytesIO
from copy import deepcopy
from zipfile import ZipFile, ZIP_DEFLATED
from hashlib import sha256
import json
import pandas as pd
from lxml import etree
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from build_first4 import text, box, line, notes, NAVY, BLUE, TEAL, ORANGE, INK, GRAY, LIGHT, BORDER, WHITE, PALE_ORANGE
from build_slides5_8 import chart, dot, PURPLE

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
TARGET=HERE.parent/'20261214_labseminar_takamoto.pptx'
STATE=HERE/'model3_manifest.json'
I=Inches


def eq(slide, fragments, x,y,w,h,size=34,align=PP_ALIGN.LEFT):
    shape=text(slide,'',x,y,w,h,size,NAVY)
    p=shape.text_frame.paragraphs[0]
    p.alignment=align
    for value,sub,col in fragments:
        r=p.add_run()
        r.text=value
        r.font.name='Cambria Math'
        r.font.size=Pt(size*.7 if sub else size)
        r.font.color.rgb=RGBColor.from_string(col)
        if sub:
            r._r.get_or_add_rPr().set('baseline','-25000')
    return shape


def page(prs,title,label,num):
    s=prs.slides.add_slide(prs.slides[3].slide_layout)
    for sh in list(s.shapes):
        sh._element.getparent().remove(sh._element)
    text(s,label,.6,.33,20,.42,20,GRAY)
    text(s,title,1.65,1.91,24,.95,34,NAVY,True)
    text(s,str(num),24.1,13.89,1.8,.52,24,GRAY,align=PP_ALIGN.RIGHT)
    return s


def conditions(s,a,b):
    box(s,1.1,3.3,24.4,1.13,LIGHT,None,True)
    text(s,a,1.38,3.43,23.84,.47,24,NAVY,True)
    text(s,b,1.38,3.98,23.84,.42,22,GRAY)


def base_terms():
    return [('θ̂',False,NAVY),('y',True,NAVY),(' = a ΔT',False,BLUE),('y',True,BLUE),
            (' + c R',False,PURPLE),('y',True,PURPLE)]


def heat_terms(prefix=' + '):
    return [(prefix+'Σ',False,GRAY),('j',True,GRAY),(' k',False,GRAY),('j',True,GRAY),
            (' I',False,GRAY),('j',True,GRAY)]


def main():
    if STATE.exists():
        state=json.loads(STATE.read_text(encoding='utf-8'))
        original=Path(state['backup']).read_bytes()
    else:
        original=TARGET.read_bytes()
        backup=HERE/f'before_model3_{datetime.now():%Y%m%d_%H%M%S}.pptx'
        backup.write_bytes(original)
        state={'backup':str(backup),'source_sha256':sha256(original).hexdigest()}
        STATE.write_text(json.dumps(state,indent=2),encoding='utf-8')
    prs=Presentation(BytesIO(original))
    oldids=list(prs.slides._sldIdLst)
    made=[]
    d=ROOT/'results/femap_deformation/comparisons/internal_zy_c1_heat_campaign'
    metrics=pd.read_csv(d/'holdout_metrics.csv')
    c=metrics.loc[metrics.evaluation.eq('matched_case_holdout')].groupby('model').rmse_urad.median()
    assert round(c['wall_only'],2)==33.83
    assert round(c['rib_side_b0'],2)==7.10
    assert round(c['rib_side_all'],2)==7.26
    coeff=pd.read_csv(d/'coefficients.csv')
    coef=coeff.loc[coeff.model.eq('rib_side_b0')].set_index('term').value
    assert round(coef['a'],2)==-27.64 and round(coef['c'],2)==-11.62

    # 5. Faithful full old model, including non-dominant-axis DC and heat gates.
    s=page(prs,'従来は、太陽面ごとの温度感度と切片から予測していた','従来の予測モデル',5)
    conditions(s,'対象：基本モデル ／ 支配軸・非支配軸の2成分を予測',
               's：太陽面 ｜ ΔTs：太陽面の中央温度 − 反対面の中央温度')
    box(s,1.1,5.0,15.4,6.72,WHITE,BORDER,True)
    text(s,'2軸の予測式',1.48,5.36,14.64,.6,28,NAVY,True)
    eq(s,[('θ̂',False,NAVY),('dom',True,NAVY),('(t) = a(s) ΔT',False,ORANGE),('s',True,ORANGE),
          ('(t) + b',False,NAVY),('dom',True,NAVY),('(s, I)',False,NAVY)],
       1.65,6.2,14.5,.85,38)
    eq(s,[('θ̂',False,NAVY),('nd',True,NAVY),('(t) = b',False,NAVY),('nd',True,NAVY),
          ('(s, I)',False,NAVY)],1.65,7.36,14.5,.85,38)
    line(s,1.48,8.52,16.12,8.52,BORDER,1.3)
    text(s,'切片は太陽面と発熱状態から予測',1.48,8.85,14.64,.6,27,NAVY,True)
    eq(s,[('b',False,NAVY),('q',True,NAVY),('(s, I) = b',False,NAVY),('0,q',True,NAVY),
          ('(s) + g',False,NAVY),('q',True,NAVY),('(s) [ k',False,GRAY),('q,P',True,GRAY),
          (' I',False,GRAY),('PROP',True,GRAY),(' + k',False,GRAY),('q,C',True,GRAY),
          (' I',False,GRAY),('PCDU',True,GRAY),(' ]',False,GRAY)],
       1.65,9.63,14.5,.9,32)
    text(s,'q = dom, nd ／ I：推進系・電源制御器のON/OFF（1/0）',
         1.48,10.83,14.64,.55,23,GRAY)

    box(s,17.2,5.0,8.3,6.72,LIGHT,None,True)
    text(s,'太陽面ごとに変わるもの',17.6,5.37,7.5,.65,28,NAVY,True)
    eq(s,[('a(s)',False,ORANGE),('：温度感度',False,ORANGE)],17.6,6.29,7.5,.65,30)
    eq(s,[('b',False,ORANGE),('0,q',True,ORANGE),('(s)',False,ORANGE),('：基準切片',False,ORANGE)],
       17.6,7.19,7.5,.7,30)
    text(s,'同じ太陽面のケース間で\n係数を共有する',17.6,8.26,7.5,1.12,25,GRAY)
    text(s,'支配軸も太陽面で切り替える',17.6,9.67,7.5,.6,26,NAVY,True)
    text(s,'±X面直射 → θx が支配軸\n±Y面直射 → θy が支配軸',17.6,10.43,7.5,1.15,24)
    text(s,'gdom = 1：±Y面直射 ／ gnd = 1：±X面直射（その他は0）。発熱項はy成分に適用。',
         1.1,12.14,24.4,.6,23,GRAY)
    box(s,1.1,13.0,24.4,.83,LIGHT,None,True)
    text(s,'太陽面に応じて、予測する軸・温度差の符号・係数を選ぶモデル。',
         1.42,13.17,23.76,.58,29,NAVY,True)
    text(s,'温度感度 a：µrad/K ／ 切片・発熱係数：µrad。非支配軸は時変温度項を持たない。',
         1.1,14.12,22,.45,20,GRAY)
    notes(s,'ICSOの既存階層SUNFACEモデル。温度入力はT_sunface−T_oppositeであり、後続頁の固定座標ΔTy=TPY−TMYと定義が異なる。\n'
          'domは±X照射でx、±Y照射でy。ndはもう一方。PROP/PCDUは±Y側にあるため発熱項のゲートはy成分を選ぶ。\n'
          'k_dom,P/Cとk_nd,P/Cは独立の係数。温度感度4、切片2軸×4面=8、発熱係数2組×2機器=4、計16係数。\n'
          '式中Iは2機器のフラグをまとめた記号。gdom(s)=1 for MY/PY, gnd(s)=1 for MX/PX、その他0。\n'
          'a(s)は同一太陽面のケース間で共有する。全太陽面で単一aとしたという意味ではない。\n'
          '出典：papers/icso/main_en.typのHIERARCHICAL SUN-FACE ΔT MODEL、およびsrc/pat_acquisition/models/sunface_deltaT_bcase_los/model.py。')
    made.append(s)

    # 6. Define the rib feature visually before using it in the prediction.
    s=page(prs,'内部パネル温度を加え、PY・MY照射で温度感度を共通化する','内部パネル温度による拡張',6)
    conditions(s,'対象：内部構造・機器追加モデル ／ 遠方場 θy',
               'リブ中央1点を追加 ｜ ΔTy = TPY − TMY（符号固定） ｜ Ij：7機器のON/OFF')
    text(s,'外板からの補間温度と、リブ中央温度との差を使う',1.1,4.82,12.9,.65,27,NAVY,True)
    box(s,1.1,5.73,12.7,4.47,LIGHT,None,True)
    # Schematic profile only: positions reflect lambda, temperatures are illustrative.
    lx,rx=2.1,12.8
    x1,x2=2.68,12.1
    y1,y2=8.7,7.15
    lam=.425/.60
    xr=x1+(x2-x1)*lam
    yi=y1+(y2-y1)*lam
    yr=6.66
    line(s,lx,9.42,13.0,9.42,GRAY,1.2,True)
    line(s,lx,9.42,lx,6.25,GRAY,1.2,True)
    text(s,'温度',1.27,6.0,1.3,.5,21,GRAY)
    line(s,x1,y1,x2,y2,BLUE,2.2)
    dot(s,x1,y1,BLUE,.11)
    dot(s,x2,y2,BLUE,.11)
    dot(s,xr,yi,BLUE,.1)
    line(s,xr,9.33,xr,yr,PURPLE,1.2,False,True)
    dot(s,xr,yr,PURPLE,.13)
    line(s,xr+.19,yi,xr+.19,yr,PURPLE,2.2,True)
    text(s,'Ry',xr+.42,6.97,1.1,.5,25,PURPLE,True)
    text(s,'リブ中央の温度 Trib',5.28,6.07,5.5,.5,24,PURPLE,True)
    text(s,'外板間の線形補間',4.45,8.6,5.3,.5,23,BLUE)
    text(s,'TMY',2.73,8.84,1.4,.45,21,BLUE)
    text(s,'TPY',11.6,6.65,1.6,.45,21,BLUE)
    text(s,'−Y外板（MY）',1.5,9.57,3.5,.47,21,GRAY,align=PP_ALIGN.CENTER)
    text(s,'内部リブの位置',7.39,9.57,3.5,.47,21,PURPLE,align=PP_ALIGN.CENTER)
    text(s,'＋Y外板（PY）',10.3,9.57,3.5,.47,21,GRAY,align=PP_ALIGN.CENTER)
    text(s,'温度分布は模式図。実測の温度値・曲線ではない。',1.1,10.3,12.7,.35,17,GRAY)
    eq(s,[('R',False,PURPLE),('y',True,PURPLE),(' = T',False,PURPLE),('rib',True,PURPLE),
          (' − [(1−λ) T',False,NAVY),('MY',True,NAVY),(' + λ T',False,NAVY),
          ('PY',True,NAVY),(']',False,NAVY)],1.1,10.72,12.7,.85,33)
    eq(s,[('λ = y',False,GRAY),('rib',True,GRAY),(' / L',False,GRAY),('y',True,GRAY),
          (' = 0.425 / 0.60',False,GRAY)],1.1,11.65,12.7,.65,26)
    text(s,'yrib：MY面からリブまでの距離 ／ Ly：外板間距離',1.1,12.36,12.7,.4,18,GRAY)

    text(s,'照射面ごとに温度感度を変えない式',14.65,4.82,10.85,.65,28,NAVY,True)
    eq(s,base_terms(),14.65,5.83,10.85,.8,37)
    eq(s,[(' + b',False,ORANGE),('0',True,ORANGE),('(s)',False,ORANGE)]+heat_terms(),
       14.65,6.75,10.85,.85,37)
    text(s,'共通：a・c・機器の発熱係数 kj',14.65,7.96,10.85,.6,28,BLUE,True)
    text(s,'太陽面別に残す：切片 b₀(s)',14.65,8.76,10.85,.6,28,ORANGE,True)
    text(s,'a = −27.64、c = −11.62 µrad/K',14.65,9.58,10.85,.6,27,NAVY)
    text(s,'30条件のケース除外RMSE中央値 [µrad]',14.65,10.53,10.85,.5,22,GRAY)
    rows=[('外板のみ・温度感度は共通',33.83),
          ('＋リブ温度・b₀だけ太陽面別',7.10),
          ('＋リブ温度・全係数を太陽面別',7.26)]
    for j,(label,value) in enumerate(rows):
        yy=11.13+j*.49
        text(s,label,14.65,yy,8.35,.46,21,BLUE if j==1 else INK,j==1)
        text(s,f'{value:.2f}',23.1,yy,2.4,.46,23,BLUE if j==1 else NAVY,True,align=PP_ALIGN.RIGHT)
    box(s,1.1,13.0,24.4,.83,LIGHT,None,True)
    text(s,'内部リブの温度を入力に加えると、PY・MY照射を共通の温度感度で予測できた。',
         1.42,13.17,23.76,.58,29,NAVY,True)
    text(s,'同じ構造・被覆条件のPY・MY直射30条件で検証。係数の数値まで別構造で共通とする主張ではない。',
         1.1,14.12,22,.45,19,GRAY)
    notes(s,'内部パネル温度としてYリブ中央1点を使う。Ry=T_rib−[(1−λ)T_MY+λT_PY]、λ=y_rib/Ly=.425/.60。\n'
          '温度分布図は定義のための模式図。温度は数値結果を描いたものではない。\n'
          '予測式θy=aΔTy+cRy+b0(s)+ΣkjIj。PY/MY直射30条件でa,c,kjを共通、b0だけ太陽面別。a=-27.64085883467854、c=-11.619240619876972µrad/K。Ijは7機器のON/OFF。\n'
          '回帰で求めたb0は全発熱フラグ0へ外挿した係数で、この組み合わせの実測条件はない。\n'
          '30条件を1つずつ丸ごと外し29条件で再推定。RMSE中央値：wall_only33.832810、rib_side_b0 7.102130、rib_side_all7.257376。最終行は温度感度・切片・発熱係数すべて太陽面別。全行に発熱フラグあり。\n'
          '内部温度項の追加により共通係数でも予測できることを示す。構造単独の因果寄与を分離した結果ではなく、任意太陽面・構造への汎化を意味しない。\n'
          '出典：docs/research_notes/261210_内部パネルによる熱LOS振れ幅の減少.md「Yリブ中央の温度を使ったLOS予測」「追加発熱ケースで検証した共通係数」、results/femap_deformation/comparisons/internal_zy_c1_heat_campaign/coefficients.csvおよびholdout_metrics.csv。')
    made.append(s)

    # 7. Define mount-gradient input and write the full intercept-free equation.
    s=page(prs,'取付面内温度差を加え、太陽面別の切片も使わず予測する','取付面内温度差による拡張',7)
    conditions(s,'対象：内部構造・機器追加モデル ／ 遠方場 θy',
               '前頁の ΔTy・Ry・Ij に、STT取付面内の温度差 ΔTm を追加する')
    box(s,1.1,5.0,10.65,7.41,WHITE,BORDER,True)
    text(s,'STT取付面（上面）を上から見る',1.5,5.37,9.85,.6,27,NAVY,True)
    box(s,2.15,6.43,8.25,3.45,LIGHT,BLUE)
    box(s,5.26,7.7,1.55,.7,BLUE,BLUE)
    text(s,'STT',5.29,7.84,1.49,.48,23,WHITE,True,align=PP_ALIGN.CENTER)
    line(s,6.03,6.98,6.03,9.26,TEAL,2.4,False,True)
    dot(s,6.03,6.98,TEAL,.12)
    dot(s,6.03,9.26,TEAL,.12)
    text(s,'T＋',6.48,6.72,2.0,.55,28,TEAL,True)
    text(s,'T−',6.48,8.98,2.0,.55,28,TEAL,True)
    line(s,2.8,9.17,2.8,7.05,GRAY,1.5,True)
    text(s,'＋y',3.02,7.3,1.3,.5,24,GRAY)
    eq(s,[('ΔT',False,TEAL),('m',True,TEAL),(' = T＋ − T−',False,TEAL)],
       1.5,10.4,9.85,.8,35,PP_ALIGN.CENTER)
    text(s,'同じ取付面内の、離れた2点の温度差',1.5,11.4,9.85,.55,24,GRAY,align=PP_ALIGN.CENTER)
    text(s,'模式図：位置・寸法は簡略化。',1.5,12.0,9.85,.4,18,GRAY,align=PP_ALIGN.CENTER)

    text(s,'温度項・発熱項の係数を共通化し、b₀ = 0 とする',12.6,4.94,12.9,.65,27,NAVY,True)
    eq(s,base_terms()+[(' + d ΔT',False,TEAL),('m',True,TEAL)],12.6,5.87,12.9,.85,37)
    eq(s,heat_terms(' + ')+[('     （b₀ = 0）',False,ORANGE)],12.6,6.79,12.9,.85,37)
    text(s,'学習ケース全体の時系列から、全係数を求め直す。',12.6,7.82,12.9,.6,26,NAVY)
    text(s,'a = −25.65、c = −11.28、d = −20.84 µrad/K',12.6,8.55,12.9,.6,25,GRAY)
    text(s,'両式とも切片ゼロとした比較：ケース別RMSEの中央値',12.6,9.35,12.9,.55,24,NAVY,True)
    ch=chart(s,12.6,10.05,12.9,2.35,['取付面内温度差なし','取付面内温度差あり'],
             [('RMSE中央値',[9.60,2.78])],12,4,colors=(BLUE,),legend=False,labels=True,labelsize=27,ticksize=20)
    for point,col in zip(ch.series[0].points,('9EABB6',TEAL)):
        point.format.fill.solid()
        point.format.fill.fore_color.rgb=RGBColor.from_string(col)
    text(s,'単位：µrad ／ PY・MY直射30条件の1条件除外評価',12.6,12.58,12.9,.4,19,GRAY)
    box(s,1.1,13.0,24.4,.83,LIGHT,None,True)
    text(s,'内部パネル温度で温度感度を共通化し、取付面内温度差で太陽面別の切片も省く。',
         1.42,13.17,23.76,.58,29,NAVY,True)
    text(s,'前頁の7.10 µradは太陽面別切片あり。9.60→2.78 µradは両式とも切片ゼロにそろえた別の比較。',
         1.1,14.12,22,.45,19,GRAY)
    notes(s,'ΔTmはΔT_PZ,y。x=0.30m固定でy=.45mの温度からy=.15mの温度を引く。STT取付面に置く温度計であり、STT機器内部の温度ではない。\n'
          '式はθy=aΔTy+cRy+dΔTm+ΣkjIj、b0=0。PY/MY直射30条件の9030時刻をまとめ、係数を同時に最小二乗で推定。前頁のa,cを固定してdだけ求めた式ではない。\n'
          'a=-25.653140、c=-11.277623、d=-20.841489µrad/K。7機器発熱フラグも含む。\n'
          'グラフは12/13ノートの取付面温度差追加なし9.60、PZ面内追加2.78µrad。どちらも切片ゼロ、30条件を1条件ずつ全時刻で外した評価。\n'
          '前頁の7.10µradはb0のみ太陽面別のモデルで、9.60と同じモデルではない。9.60と9.52も前者がb0=0、後者が全条件共通のb0を持つ点で異なる。\n'
          '取付面の熱回転だけを因果分離した結果ではない。PZ/MZ面内温度差には相関0.999があり、各面の寄与分離は未検証。\n'
          '出典：docs/research_notes/261213_取付面温度差を用いた切片なし熱LOS予測の一般化.md「係数の推定方法」「反対面配置で分かったこと」、oblique_zero_b0_coefficients.csv。')
    made.append(s)

    # Replace only old slide 5 with the three slides, moving all subsequent slides.
    newids=list(prs.slides._sldIdLst)[-3:]
    for el in list(prs.slides._sldIdLst):
        prs.slides._sldIdLst.remove(el)
    for el in oldids[:4]+newids+oldids[5:]:
        prs.slides._sldIdLst.append(el)
    prs.part.drop_rel(oldids[4].rId)
    buf=BytesIO()
    prs.save(buf)
    buf.seek(0)
    changed_parts={'ppt/presentation.xml','ppt/_rels/presentation.xml.rels','[Content_Types].xml'}
    output=BytesIO()
    with ZipFile(BytesIO(original)) as source,ZipFile(buf) as generated:
        added=set(generated.namelist())-set(source.namelist())
        oldct=etree.fromstring(source.read('[Content_Types].xml'))
        newct=etree.fromstring(generated.read('[Content_Types].xml'))
        keys={(e.tag,e.get('Extension') or e.get('PartName')) for e in oldct}
        for e in newct:
            k=(e.tag,e.get('Extension') or e.get('PartName'))
            if k not in keys:
                oldct.append(deepcopy(e))
                keys.add(k)
        ct=etree.tostring(oldct,xml_declaration=True,encoding='UTF-8',standalone=True)
        with ZipFile(output,'w',ZIP_DEFLATED) as out:
            for entry in source.infolist():
                blob=ct if entry.filename=='[Content_Types].xml' else generated.read(entry.filename) if entry.filename in changed_parts else source.read(entry.filename)
                out.writestr(entry,blob)
            for name in sorted(added):
                out.writestr(name,generated.read(name))
    candidate=HERE/'model3_candidate.pptx'
    candidate.write_bytes(output.getvalue())
    check=Presentation(candidate)
    assert len(check.slides)==len(oldids)+2
    with ZipFile(BytesIO(original)) as a,ZipFile(candidate) as b:
        modified={n for n in a.namelist() if a.read(n)!=b.read(n)}
    assert modified==changed_parts,modified
    # Check slide references, not just the number of retained slides.
    original_prs=Presentation(BytesIO(original))
    for oldindex,newindex in [(j,j) for j in range(4)]+[(j,j+2) for j in range(5,len(oldids))]:
        assert etree.tostring(original_prs.slides[oldindex]._element)==etree.tostring(check.slides[newindex]._element)
    for slide in list(check.slides)[4:7]:
        for sh in slide.shapes:
            assert sh.left>=0 and sh.top>=0
            assert sh.left+sh.width<=check.slide_width+I(.02),sh.name
            assert sh.top+sh.height<=check.slide_height+I(.02),sh.name
    state.update(candidate=str(candidate),modified=sorted(modified),added=sorted(added))
    STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
    preview=Presentation(candidate)
    for idx,el in reversed(list(enumerate(list(preview.slides._sldIdLst)))):
        if idx not in range(4,7):
            preview.slides._sldIdLst.remove(el)
            preview.part.drop_rel(el.rId)
    preview.save(HERE/'model3_preview.pptx')
    print('Three slides created. Total:',len(check.slides))
    print('Existing slide contents unchanged; only old slide 5 replaced by three slides.')
    print('Candidate:',candidate)


if __name__=='__main__':
    main()
