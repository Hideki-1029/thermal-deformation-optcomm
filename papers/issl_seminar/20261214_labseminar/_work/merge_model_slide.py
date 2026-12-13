"""Merge the two model-extension slides into the actual model under evaluation."""
from pathlib import Path
from io import BytesIO
from datetime import datetime
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
import json
from lxml import etree
from pptx import Presentation
from pptx.util import Pt
from pptx.dml.color import RGBColor
from pptx.opc.packuri import PackURI
from pptx.enum.text import PP_ALIGN
from build_first4 import text, box, line, notes, NAVY, BLUE, TEAL, GRAY, LIGHT, BORDER, WHITE
from build_slides5_8 import dot, PURPLE
from build_model3 import eq, base_terms, heat_terms

HERE=Path(__file__).resolve().parent
TARGET=HERE.parent/'20261214_labseminar_takamoto.pptx'
STATE=HERE/'merged_model_manifest.json'


def main():
    if STATE.exists():
        state=json.loads(STATE.read_text(encoding='utf-8'))
        original=Path(state['backup']).read_bytes()
    else:
        original=TARGET.read_bytes()
        backup=HERE/f'before_merge_model_{datetime.now():%Y%m%d_%H%M%S}.pptx'
        backup.write_bytes(original)
        state={'backup':str(backup),'source_sha256':sha256(original).hexdigest()}
        STATE.write_text(json.dumps(state,indent=2),encoding='utf-8')
    prs=Presentation(BytesIO(original))
    # python-pptx renames slide parts on initial Slides access. Preserve original
    # names so selective ZIP replacement also works for a reordered source deck.
    part_names={id(p):str(p.partname).lstrip('/') for p in prs.part.package.iter_parts()}
    slide=prs.slides[5]
    assert '内部パネル温度' in slide.shapes[1].text
    assert '取付面内温度差' in prs.slides[6].shapes[1].text
    for sh in list(slide.shapes):
        sh._element.getparent().remove(sh._element)
    text(slide,'今回検証する予測モデル',.6,.33,20,.42,20,GRAY)
    text(slide,'今回検証する予測式：内部パネル温度と取付面内温度差を加える',
         1.65,1.91,24,.95,34,NAVY,True)
    text(slide,'6',24.1,13.89,1.8,.52,24,GRAY,align=PP_ALIGN.RIGHT)

    box(slide,1.1,3.25,24.4,2.2,LIGHT,BLUE,True)
    text(slide,'内部構造・機器追加モデルの遠方場 θy を例に示す',1.48,3.49,23.64,.5,24,NAVY,True)
    eq(slide,base_terms()+[(' + d ΔT',False,TEAL),('m',True,TEAL)]+heat_terms(),
       1.48,4.13,23.64,.85,43,PP_ALIGN.CENTER)
    legend=text(slide,'',1.48,5.0,23.64,.4,21)
    lp=legend.text_frame.paragraphs[0]
    lp.alignment=PP_ALIGN.CENTER
    for j,(label,col) in enumerate([('外板間温度差',BLUE),('内部リブ温度',PURPLE),
                                     ('取付面内温度差',TEAL),('機器の発熱状態',GRAY)]):
        run=lp.add_run()
        run.text=('  ／  ' if j else '')+label
        run.font.name='Meiryo'
        run.font.size=Pt(21)
        run.font.bold=True
        run.font.color.rgb=RGBColor.from_string(col)
    text(slide,'ΔTy = TPY − TMY（照射面で符号を変えない） ／ Ij：機器 j のON/OFF（1/0）',
         1.1,5.82,24.4,.6,25,NAVY)
    text(slide,'同じ構成・出力軸で係数 a・c・d・kj を共有。太陽面別の切片は置かない。',
         1.1,6.52,24.4,.65,28,BLUE,True)

    # Feature definition 1: internal rib departure from a linear wall interpolation.
    box(slide,1.1,7.45,11.9,5.13,WHITE,BORDER,True)
    text(slide,'① 内部パネル温度 Ry',1.48,7.73,11.14,.6,29,PURPLE,True)
    text(slide,'リブ中央温度と、外板間の補間温度との差',1.48,8.43,11.14,.5,24,GRAY)
    x1,x2=2.1,11.7
    y1,y2=10.65,9.9
    lam=.425/.6
    xr=x1+(x2-x1)*lam
    yi=y1+(y2-y1)*lam
    yr=9.28
    line(slide,x1,y1,x2,y2,BLUE,2)
    for x,y in [(x1,y1),(x2,y2),(xr,yi)]:
        dot(slide,x,y,BLUE,.085)
    line(slide,xr,10.99,xr,yr,PURPLE,1.1,False,True)
    dot(slide,xr,yr,PURPLE,.11)
    line(slide,xr+.16,yi,xr+.16,yr,PURPLE,2,True)
    text(slide,'Ry',xr+.36,9.43,1.1,.45,24,PURPLE,True)
    text(slide,'Trib',xr-1.28,9.02,1.2,.45,22,PURPLE,True)
    text(slide,'TMY',1.57,10.84,1.6,.42,20,BLUE)
    text(slide,'TPY',11.14,10.05,1.6,.42,20,BLUE)
    text(slide,'温度分布の模式図',2.0,9.21,4.3,.4,18,GRAY)
    eq(slide,[('R',False,PURPLE),('y',True,PURPLE),(' = T',False,PURPLE),('rib',True,PURPLE),
              (' − [(1−λ) T',False,NAVY),('MY',True,NAVY),(' + λ T',False,NAVY),
              ('PY',True,NAVY),(']',False,NAVY)],1.48,11.36,11.14,.7,29)
    text(slide,'λ：MY面からリブまでの距離 ／ 外板間距離',1.48,12.1,11.14,.4,19,GRAY)

    # Feature definition 2: two mounting-panel probes around the STT.
    box(slide,13.6,7.45,11.9,5.13,WHITE,BORDER,True)
    text(slide,'② STT取付面内温度差 ΔTm',13.98,7.73,11.14,.6,29,TEAL,True)
    box(slide,14.62,8.82,4.75,2.32,LIGHT,BLUE)
    box(slide,16.43,9.66,1.08,.58,BLUE,BLUE)
    text(slide,'STT',16.48,9.79,.98,.4,19,WHITE,True,align=PP_ALIGN.CENTER)
    line(slide,16.97,9.08,16.97,10.9,TEAL,1.7,False,True)
    for yy in (9.08,10.9):
        dot(slide,16.97,yy,TEAL,.09)
    text(slide,'T＋',17.35,8.92,1.4,.45,22,TEAL,True)
    text(slide,'T−',17.35,10.65,1.4,.45,22,TEAL,True)
    text(slide,'同じ取付面内の\n離れた2点を測る',20.0,9.21,5.12,1.3,25,NAVY)
    eq(slide,[('ΔT',False,TEAL),('m',True,TEAL),(' = T＋ − T−',False,TEAL)],
       13.98,11.36,11.14,.7,32,PP_ALIGN.CENTER)
    text(slide,'上面の取付面を上から見た模式図',13.98,12.1,11.14,.4,19,GRAY,align=PP_ALIGN.CENTER)

    box(slide,1.1,13.0,24.4,.83,LIGHT,None,True)
    text(slide,'これ以降、この予測式の精度と、学習していない条件への適用を検証する。',
         1.42,13.17,23.76,.58,29,NAVY,True)
    text(slide,'構成・予測軸に応じて温度特徴量と係数を同定する。図は入力の定義を示す模式図。',
         1.1,14.12,22,.45,20,GRAY)
    notes(slide,'本頁が今回の数値評価で検証する最終予測式の説明。θy=aΔTy+cRy+dΔTm+ΣkjIj。太陽面別切片を含めない。途中段階のb0(s)付き式・係数・RMSEは載せない。\n'
          '内部構造・機器追加モデル（internal_zy_c1）の遠方場θyを例示する。ΔTy=TPY−TMYで照射面に依存せず符号を固定する。\n'
          'Ry=T_rib−[(1−λ)TMY+λTPY]、λ=y_rib/Ly=.425/.60。内部リブ中央1点の温度を使い、線形補間値からのずれを表す。温度分布は説明用模式図。\n'
          'ΔTmはSTT取付面PZのy方向2点差。x=.30m固定、y=.45mからy=.15mを引く。図は取付面を上から見た模式図で寸法は簡略化。\n'
          'Ijは7機器のON/OFF。係数a,c,d,kjを複数学習ケースの全時刻から同時に最小二乗で求め、学習ケース間で共有する。評価条件の初期LOSは入力しない。\n'
          '共通化は同じ構成・出力軸の範囲であり、構造間で同一係数を流用しない。リブのない隣接面モデルではRyを用いず、両取付面内温度差と外板温度差を入力にする。\n'
          '次の予測精度比較では両式とも切片ゼロにそろえ、取付面内温度差の追加有無を評価する。\n'
          '出典：docs/research_notes/261213_取付面温度差を用いた切片なし熱LOS予測の一般化.md、261210_内部パネルによる熱LOS振れ幅の減少.md。')

    removed=prs.slides._sldIdLst[6]
    prs.slides._sldIdLst.remove(removed)
    prs.part.drop_rel(removed.rId)
    # Restore package part names before serializing; all untouched ZIP members
    # can then be retained exactly, including the user's earlier adjustments.
    for p in prs.part.package.iter_parts():
        if id(p) in part_names:
            p._partname=PackURI('/'+part_names[id(p)])
    changed={part_names[id(slide.part)],part_names[id(slide.notes_slide.part)],
             'ppt/presentation.xml','ppt/_rels/presentation.xml.rels'}
    buf=BytesIO()
    prs.save(buf)
    buf.seek(0)
    output=BytesIO()
    with ZipFile(BytesIO(original)) as before,ZipFile(buf) as generated:
        with ZipFile(output,'w',ZIP_DEFLATED) as out:
            for entry in before.infolist():
                out.writestr(entry,generated.read(entry.filename) if entry.filename in changed else before.read(entry.filename))
    candidate=HERE/'merged_model_candidate.pptx'
    candidate.write_bytes(output.getvalue())
    check=Presentation(candidate)
    old=Presentation(BytesIO(original))
    assert len(check.slides)==len(old.slides)-1
    for j in range(len(old.slides)):
        if j not in (5,6):
            k=j if j<6 else j-1
            assert etree.tostring(old.slides[j]._element)==etree.tostring(check.slides[k]._element)
    visible='\n'.join(sh.text for sh in check.slides[5].shapes if sh.has_text_frame)
    assert '今回検証する予測式' in visible
    assert 'b₀' not in visible and 'b0' not in visible
    with ZipFile(BytesIO(original)) as a,ZipFile(candidate) as b:
        modified={n for n in a.namelist() if a.read(n)!=b.read(n)}
    assert modified==changed,modified
    state.update(candidate=str(candidate),modified=sorted(modified))
    STATE.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
    preview=Presentation(candidate)
    for index,el in reversed(list(enumerate(list(preview.slides._sldIdLst)))):
        if index!=5:
            preview.slides._sldIdLst.remove(el)
            preview.part.drop_rel(el.rId)
    preview.save(HERE/'merged_model_preview.pptx')
    print('Merged p.6 and p.7. Total slides:',len(check.slides))
    print('All other slide contents preserved. Candidate:',candidate)


if __name__=='__main__':
    main()
