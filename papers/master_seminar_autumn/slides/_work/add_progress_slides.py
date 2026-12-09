from pathlib import Path
from copy import deepcopy
from io import BytesIO
from math import sin, cos, radians
from zipfile import ZipFile, ZIP_DEFLATED
import shutil

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.oxml.xmlchemy import OxmlElement

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'ja_ICSO2026_slides_takamoto.pptx'
BACKUP = HERE / 'ja_ICSO2026_slides_takamoto_before_progress.pptx'
NAVY='082B52'; BLUE='1B74AA'; CYAN='5BB5D8'; INK='232B34'; GRAY='666F79'
LIGHT='F2F7FA'; BORDER='C6D6E2'; ORANGE='D87A28'; WHITE='FFFFFF'
I=Inches

def text(slide, content, x,y,w,h, size=32,color=INK,bold=False,align=PP_ALIGN.LEFT):
    s=slide.shapes.add_textbox(I(x),I(y),I(w),I(h))
    tf=s.text_frame
    tf.word_wrap=True
    tf.margin_left=tf.margin_right=I(.04)
    tf.margin_top=tf.margin_bottom=I(.02)
    for i,line in enumerate(content.split('\n')):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        p.alignment=align; p.space_after=Pt(8)
        r=p.add_run(); r.text=line
        r.font.name='Arial'; r.font.size=Pt(size); r.font.bold=bold
        r.font.color.rgb=RGBColor.from_string(color)
        ea=OxmlElement('a:ea'); ea.set('typeface','Meiryo'); r._r.get_or_add_rPr().append(ea)
    return s

def box(slide,x,y,w,h,fill=WHITE,line=BORDER,radius=False):
    s=slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,I(x),I(y),I(w),I(h))
    s.fill.solid(); s.fill.fore_color.rgb=RGBColor.from_string(fill)
    s.line.color.rgb=RGBColor.from_string(line); s.line.width=Pt(1.5)
    if radius: s.adjustments[0]=.07
    return s

def line(slide,x1,y1,x2,y2,color=GRAY,width=2,dash=False,arrow=False):
    s=slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,I(x1),I(y1),I(x2),I(y2))
    s.line.color.rgb=RGBColor.from_string(color); s.line.width=Pt(width)
    if dash: s.line.dash_style=MSO_LINE_DASH_STYLE.DASH
    if arrow:
        el=OxmlElement('a:tailEnd'); el.set('type','triangle'); el.set('w','sm'); el.set('len','sm')
        s.line._get_or_add_ln().append(el)
    return s

def arc(slide,cx,cy,r,a,b,color):
    pts=[(cx+r*sin(radians(a+(b-a)*i/20)),cy+r*cos(radians(a+(b-a)*i/20))) for i in range(21)]
    f=slide.shapes.build_freeform(I(pts[0][0]),I(pts[0][1]))
    f.add_line_segments([(I(x),I(y)) for x,y in pts[1:]],close=False)
    s=f.convert_to_shape(); s.fill.background(); s.line.color.rgb=RGBColor.from_string(color); s.line.width=Pt(2.5)
    return s

def page(p,title,label):
    s=p.slides.add_slide(p.slides[-1].slide_layout)
    for sh in list(s.shapes): sh._element.getparent().remove(sh._element)
    text(s,'まとめ・現在の取り組み',.6,.3265,20,.38,size=20,color=GRAY)
    text(s,title,1.61,1.9167,23.89,1.0,size=32,color=NAVY,bold=True)
    text(s,label,22.4,13.89,3.6,.52,size=26,color=GRAY,align=PP_ALIGN.RIGHT)
    return s

def replace(shape,value):
    p=deepcopy(shape.text_frame.paragraphs[0]._p)
    for child in list(p):
        if child.tag.endswith('}r') or child.tag.endswith('}br') or child.tag.endswith('}fld'): p.remove(child)
    r=OxmlElement('a:r')
    old=shape.text_frame.paragraphs[0].runs
    if old and old[0]._r.rPr is not None: r.append(deepcopy(old[0]._r.rPr))
    t=OxmlElement('a:t'); t.text=value; r.append(t)
    end=p.find('{http://schemas.openxmlformats.org/drawingml/2006/main}endParaRPr')
    if end is not None: p.insert(list(p).index(end),r)
    else: p.append(r)
    body=shape.text_frame._txBody
    for child in list(body):
        if child.tag.endswith('}p'): body.remove(child)
    body.append(p)

def main():
    HERE.mkdir(exist_ok=True)
    if BACKUP.exists(): raise RuntimeError('Backup exists; refusing to apply changes twice')
    shutil.copy2(SOURCE,BACKUP)
    p=Presentation(SOURCE)
    assert len(p.slides)==23
    summary=p.slides[-1]
    s=page(p,'熱・構造モデルの自動生成により、衛星構成のパラメトリック解析を実行','進捗 1/2')
    text(s,'解析環境を整備',1.1,3.08,13,.65,size=34,color=BLUE,bold=True)
    box(s,1.1,4.12,4.4,2.7,LIGHT,CYAN,True)
    text(s,'共通の構成定義',1.38,4.42,3.9,.6,size=30,color=NAVY,bold=True)
    text(s,'形状・配置・材料\n熱結合・発熱など',1.38,5.22,3.9,1.3,size=28)
    line(s,5.55,5.45,6.3,5.45,BLUE,2.5)
    line(s,6.3,4.78,6.3,6.12,BLUE,2.5)
    line(s,6.3,4.78,6.85,4.78,BLUE,2.5,arrow=True)
    line(s,6.3,6.12,6.85,6.12,BLUE,2.5,arrow=True)
    box(s,6.9,4.12,7.05,1.2,WHITE,CYAN,True)
    text(s,'Thermal Desktop：熱モデル',7.15,4.43,6.6,.6,size=29,color=NAVY)
    box(s,6.9,5.64,7.05,1.2,WHITE,CYAN,True)
    text(s,'Femap / Nastran：構造モデル',7.15,5.95,6.6,.6,size=29,color=NAVY)
    text(s,'変更する構成パラメータ',1.1,7.38,12.9,.65,size=32,color=NAVY,bold=True)
    text(s,'STT / LCTの配置  ／  内部パネル  ／  内部機器',1.1,8.16,13.1,.7,size=29)
    line(s,1.1,9.22,13.95,9.22,BORDER,1.2)
    text(s,'現在の進捗',1.1,9.63,12,.65,size=32,color=BLUE,bold=True)
    text(s,'• 配置変更モデルで熱LOSと予測性能を評価\n• 内部パネル・機器追加モデルで解析を進行',1.1,10.47,13.1,1.55,size=29)
    text(s,'内部パネル・機器を追加したモデル',15.05,3.08,10.45,.65,size=32,color=NAVY,bold=True)
    ph=box(s,15.05,4.12,10.45,7.05,LIGHT,BORDER,True)
    ph.line.dash_style=MSO_LINE_DASH_STYLE.DASH
    ph.name='TD screenshot placeholder — internal_zy_c1'
    text(s,'Thermal Desktop\nスクリーンショット挿入位置',15.5,6.5,9.55,1.5,size=32,color=GRAY,align=PP_ALIGN.CENTER)
    text(s,'internal_zy_c1：内部パネル ＋ BAT / OBC / TX / RW / GYRO',15.05,11.4,10.45,.9,size=23,color=GRAY)
    box(s,1.1,12.55,24.4,.85,LIGHT,LIGHT,True)
    text(s,'構成ごとに係数を再同定し、温度特徴量・モデル形の適用範囲を検証する。',1.35,12.7,23.9,.6,size=30,color=NAVY)

    s=page(p,'捕捉カメラの星観測でSTT–CCD間を校正し、熱予測係数の更新につなげる','進捗 2/2')
    text(s,'想定構成：反対面のSTTと、LCTに隣接したCCD',1.1,3.08,14.3,.65,size=30,color=NAVY,bold=True)
    # Editable 2D bus and instrument geometry. Angles are exaggerated.
    box(s,4.1,5.65,6.4,3.8,LIGHT,BORDER)
    text(s,'衛星バス',5.8,7.05,3,.65,size=32,color=GRAY,align=PP_ALIGN.CENTER)
    box(s,6.25,4.8,1.65,.85,WHITE,BLUE)
    text(s,'STT',6.3,4.97,1.55,.5,size=28,color=BLUE,bold=True,align=PP_ALIGN.CENTER)
    line(s,7.075,4.8,7.27,3.88,BLUE,2.8,arrow=True)
    text(s,'星観測・姿勢基準',7.7,4.0,5.8,.6,size=27,color=BLUE)
    box(s,5.2,9.45,2.25,1.4,WHITE,ORANGE)
    text(s,'LCT',5.3,9.9,2.05,.6,size=32,color=ORANGE,bold=True,align=PP_ALIGN.CENTER)
    box(s,8.75,9.45,1.15,.8,WHITE,BLUE)
    text(s,'CCD',8.79,9.64,1.07,.45,size=23,color=BLUE,bold=True,align=PP_ALIGN.CENTER)
    line(s,6.325,10.85,7.28,12.6,ORANGE,3,arrow=True)
    line(s,9.325,10.25,9.82,12.6,BLUE,3,arrow=True)
    text(s,'LCT送信軸',3.7,11.7,3.3,.6,size=26,color=ORANGE)
    text(s,'CCD視線',10.05,11.65,3.5,.6,size=26,color=BLUE)
    # Pair-wise stellar referencing; this is not a physical light path.
    line(s,8.0,5.08,14.25,5.08,BLUE,1.6,True)
    line(s,14.25,5.08,14.25,9.83,BLUE,1.6,True)
    line(s,14.25,9.83,10.0,9.83,BLUE,1.6,True)
    text(s,'星観測による\n相対アライメント\nの推定',10.65,6.55,3.5,1.95,size=24,color=BLUE)
    text(s,'概念図：寸法・角度差は誇張。公称の取付角は校正済みとして扱う。',1.1,13.12,13.9,.6,size=20,color=GRAY)
    # Common-origin angular comparison removes the nominal opposite-face mounting.
    box(s,15.2,3.25,10.3,4.7,LIGHT,LIGHT,True)
    text(s,'角度差の内訳（公称アライメント除去後）',15.5,3.5,9.8,.6,size=27,color=NAVY,bold=True)
    cx,cy=17.0,4.65
    for angle,col,dashed in [(-18,GRAY,True),(8,BLUE,False),(32,ORANGE,False)]:
        line(s,cx,cy,cx+2.6*sin(radians(angle)),cy+2.6*cos(radians(angle)),col,2.4,dashed,True)
    arc(s,cx,cy,1.0,-18,8,BLUE)
    arc(s,cx,cy,1.55,8,32,ORANGE)
    text(s,'STT基準',15.45,7.2,2.8,.5,size=20,color=GRAY)
    text(s,'CCD',17.35,7.2,1.3,.5,size=20,color=BLUE)
    text(s,'LCT',18.9,6.75,1.3,.5,size=20,color=ORANGE)
    text(s,'観測する角度差\nSTT–CCD',20.0,4.55,5.0,1.1,size=27,color=BLUE,bold=True)
    text(s,'別途評価する残留角\nCCD–LCT',20.0,6.0,5.0,1.1,size=27,color=ORANGE,bold=True)
    text(s,'星観測 → 係数の同定・更新 → 温度FF',15.2,8.35,10.3,.65,size=28,color=NAVY,bold=True)
    text(s,'観測後は温度から予測し、捕捉前の指向を補正',15.2,9.2,10.3,.7,size=27)
    line(s,15.2,10.24,25.5,10.24,BORDER,1.2)
    text(s,'現在：先行研究・実現可能性を調査中',15.2,10.62,10.3,.65,size=29,color=BLUE,bold=True)
    text(s,'星の観測可能性・角度精度／係数の同定条件\nCCD–LCT間の残留熱誤差を確認する',15.2,11.5,10.3,1.35,size=27)

    # Summary-only updates; preserve the reported ICSO result figures.
    updates={
        8:'現在の取り組み 01  モデルの一般化',
        9:'現在の取り組み 02  星観測による校正',
        10:'ICSOでの検証範囲',
        12:'進捗と次の検証',
        13:'熱・構造モデルの自動生成環境を整備。配置・内部構造を変え、温度差モデルの適用範囲を検証中。',
        14:'現状の制約',
        16:'検討中の方法',
        17:'捕捉前の星観測でSTT–CCD間を校正し、熱予測係数の更新と観測後の温度FFにつなげる。',
    }
    for i,value in updates.items(): replace(summary.shapes[i],value)
    # Insert the two progress slides after section 05 and before the existing summary.
    ids=p.slides._sldIdLst
    last=ids[22]; ids.remove(last); ids.append(last)
    buf=BytesIO(); p.save(buf); buf.seek(0)
    # Transplant only the three summary-section slides and required package indexes.
    # Every existing slide and resource outside this section stays byte-for-byte intact.
    changed={'ppt/slides/slide23.xml','ppt/presentation.xml','ppt/_rels/presentation.xml.rels','[Content_Types].xml'}
    with ZipFile(BACKUP) as original, ZipFile(buf) as generated:
        before=set(original.namelist()); new=set(generated.namelist())-before
        out=BytesIO()
        with ZipFile(out,'w',ZIP_DEFLATED) as result:
            for info in original.infolist():
                result.writestr(info,generated.read(info.filename) if info.filename in changed else original.read(info.filename))
            for name in sorted(new): result.writestr(name,generated.read(name))
    SOURCE.write_bytes(out.getvalue())
    with ZipFile(BACKUP) as a, ZipFile(SOURCE) as b:
        existing_changes=[name for name in a.namelist() if a.read(name)!=b.read(name)]
        assert set(existing_changes)==changed,existing_changes
    reopened=Presentation(SOURCE)
    assert len(reopened.slides)==25
    assert '自動生成' in reopened.slides[22].shapes[1].text
    assert '星観測' in reopened.slides[23].shapes[1].text
    assert reopened.slides[24].shapes[5].text==summary.shapes[5].text
    print('Saved',SOURCE)
    print('Existing package entries changed:',existing_changes)
    print('Slides 1-22 and their resources preserved byte-for-byte. Total: 25 slides.')

if __name__=='__main__': main()
