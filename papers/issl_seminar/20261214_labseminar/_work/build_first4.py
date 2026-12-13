"""Build the first four slides; retain the rest of the user's deck."""
from pathlib import Path
from copy import deepcopy
from io import BytesIO
from math import sin, cos, radians
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.oxml.xmlchemy import OxmlElement

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'source_for_review.pptx'
NAVY, BLUE, TEAL, ORANGE = '082B52', '1B74AA', '168978', 'B85F24'
INK, GRAY, LIGHT, BORDER = '232B34', '666F79', 'F2F7FA', 'CDDBE5'
WHITE, PALE_ORANGE = 'FFFFFF', 'FCF3EB'
I = Inches


def text(slide, value, x, y, w, h, size=30, color=INK, bold=False,
         align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP):
    shape = slide.shapes.add_textbox(I(x), I(y), I(w), I(h))
    shape.name = value.replace('\n', ' ')[:90]
    tf = shape.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = I(.04)
    tf.margin_top = tf.margin_bottom = I(.02)
    for j, line in enumerate(value.split('\n')):
        p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(7)
        p.space_before = Pt(0)
        p.line_spacing = 1.12
        r = p.add_run()
        r.text = line
        r.font.name = 'Arial'
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = RGBColor.from_string(color)
        ea = OxmlElement('a:ea')
        ea.set('typeface', 'Meiryo')
        r._r.get_or_add_rPr().append(ea)
    return shape


def box(slide, x, y, w, h, fill=LIGHT, stroke=BORDER, radius=False):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
                                I(x), I(y), I(w), I(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = RGBColor.from_string(fill)
    if stroke:
        sh.line.color.rgb = RGBColor.from_string(stroke)
        sh.line.width = Pt(1.2)
    else:
        sh.line.fill.background()
    if radius:
        sh.adjustments[0] = .05
    return sh


def line(slide, x1, y1, x2, y2, color=BLUE, width=2, arrow=False, dash=False):
    sh = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, I(x1), I(y1), I(x2), I(y2))
    sh.line.color.rgb = RGBColor.from_string(color)
    sh.line.width = Pt(width)
    if dash:
        sh.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    if arrow:
        el = OxmlElement('a:tailEnd')
        el.set('type', 'triangle')
        sh.line._get_or_add_ln().append(el)
    return sh


def polygon(slide, points, fill, stroke=BORDER):
    f = slide.shapes.build_freeform(I(points[0][0]), I(points[0][1]))
    f.add_line_segments([(I(x), I(y)) for x, y in points[1:]], close=True)
    sh = f.convert_to_shape()
    sh.fill.solid()
    sh.fill.fore_color.rgb = RGBColor.from_string(fill)
    sh.line.color.rgb = RGBColor.from_string(stroke)
    sh.line.width = Pt(1.5)
    return sh


def clear(slide):
    for sh in list(slide.shapes):
        sh._element.getparent().remove(sh._element)


def page(prs, title, label, number):
    slide = prs.slides.add_slide(prs.slide_layouts[2])
    clear(slide)
    text(slide, label, .6, .33, 20, .42, size=20, color=GRAY)
    text(slide, title, 1.65, 1.91, 24.0, .95, size=34, bold=True, color=NAVY)
    text(slide, f'{number} / 14', 23.2, 13.89, 2.7, .52, size=24,
         color=GRAY, align=PP_ALIGN.RIGHT)
    return slide


def notes(slide, value):
    slide.notes_slide.notes_text_frame.text = value


def cube(slide, x, y, internal=False, adjacent=False):
    """Editable schematic: +Z top, +X right, -Z lower mounting face."""
    w, h, dx, dy = 3.5, 3.5, 1.12, -.72
    polygon(slide, [(x,y), (x+dx,y+dy), (x+w+dx,y+dy), (x+w,y)], 'E2ECF3', BLUE)
    polygon(slide, [(x+w,y), (x+w+dx,y+dy), (x+w+dx,y+h+dy), (x+w,y+h)], 'D3E2EE', BLUE)
    box(slide, x, y, w, h, 'F2F7FA', BLUE)
    if internal:
        polygon(slide, [(x+.08,y+2.05), (x+dx,y+1.34),
                        (x+w+dx-.08,y+1.34), (x+w-.08,y+2.05)], 'D5EDE5', TEAL)
        line(slide, x+2.3, y+.12, x+2.3, y+2.04, TEAL, 3)
        line(slide, x+2.3, y+.12, x+3.3, y-.51, TEAL, 2)
        # Additional internal components are schematic, not detailed geometry.
        for bx, by in [(x+.42,y+2.67),(x+2.42,y+2.64),(x+.4,y+.67)]:
            box(slide, bx, by, .54, .44, 'E7DDF1', '9C86B0')
    if adjacent:
        polygon(slide, [(x+w+.34,y+.65), (x+w+.91,y+.28),
                        (x+w+.91,y+1.11), (x+w+.34,y+1.48)], BLUE, BLUE)
        text(slide, 'STT', x+w+.18, y+1.68, 1.24, .48,
             size=21, color=BLUE, bold=True, align=PP_ALIGN.CENTER)
    else:
        box(slide, x+1.25, y-.74, 1.05, .54, BLUE, BLUE)
        text(slide, 'STT', x+1.05, y-1.25, 1.5, .5,
             size=23, color=BLUE, bold=True, align=PP_ALIGN.CENTER)
    box(slide, x+1.15, y+h, 1.2, .54, ORANGE, ORANGE)
    text(slide, 'LCT', x+1.0, y+h+.7, 1.5, .5,
         size=23, color=ORANGE, bold=True, align=PP_ALIGN.CENTER)


def main():
    prs = Presentation(SOURCE)
    original_ids = list(prs.slides._sldIdLst)
    original_tail_xml = [deepcopy(s._element) for s in list(prs.slides)[4:]]
    made = []

    # 1. Keep the laboratory's title master, with a shorter main title.
    s = prs.slides.add_slide(prs.slide_layouts[0])
    clear(s)
    text(s, '衛星光通信の初期指向に向けた\n熱変形予測',
         10.2, 6.3, 15.2, 1.95, size=44, color=NAVY, bold=True,
         align=PP_ALIGN.RIGHT)
    text(s, '取付面温度差によるモデル拡張と\n星観測による軌道上校正の検討',
         11.2, 8.7, 14.2, 1.4, size=30, color=BLUE, align=PP_ALIGN.RIGHT)
    text(s, 'H. TAKAMOTO, K. Takashima, Y. Kusano, S. Ikari, R. Funase\n東京大学',
         10.7, 11.0, 14.7, 1.2, size=23, color=GRAY, align=PP_ALIGN.RIGHT)
    text(s, '全体輪講 ｜ 2026年12月14日', 16.3, 13.58, 9.1, .65,
         size=28, align=PP_ALIGN.RIGHT)
    notes(s, '発表の軸は、温度による熱変形予測の適用範囲を広げ、地上解析と実機の差を星観測で補うこと。\n'
          '前半は解析結果、後半のSTT–CCD校正は提案・評価計画として区別する。')
    made.append(s)

    # 2. Two research questions; separate demonstrated results from plans.
    s = page(prs, '前回までの成果と、今回取り組む二つの課題', '研究の全体像', 2)
    box(s, 1.1, 3.35, 24.4, 2.03, LIGHT, None, True)
    text(s, '前回まで', 1.45, 3.66, 2.6, .6, 28, BLUE, True)
    text(s, '温度から熱変形を予測し、初期捕捉の走査中心を補正',
         4.5, 3.65, 20.3, .68, 32, NAVY, True)
    text(s, '固定した簡略バス・固定したSTT/LCT配置で数値検証',
         4.5, 4.49, 20.3, .58, 27, GRAY)
    for x, num, col, fill, heading, question, method, status in [
        (1.1, '01', BLUE, LIGHT, '構成・条件への拡張',
         '内部構造や機器配置が変わっても\n温度から予測できるか？',
         '構造・配置を変更 → 温度特徴量を見直す', '今回の報告：予測モデルの検証結果'),
        (13.65, '02', ORANGE, PALE_ORANGE, '実機との差の補正',
         '地上解析と実機に差があっても\n観測を使って補えるか？',
         '地上モデル ＋ STT–CCDの星観測', '今回の報告：校正方法と評価計画')]:
        box(s, x, 6.03, 11.85, 5.25, WHITE, BORDER, True)
        box(s, x, 6.03, .12, 5.25, col, None)
        text(s, num, x+.38, 6.43, 1.0, .7, 34, col, True)
        text(s, heading, x+1.55, 6.48, 9.9, .7, 34, NAVY, True)
        text(s, question, x+.5, 7.7, 10.85, 1.65, 32)
        text(s, method, x+.5, 9.56, 10.85, .65, 25, GRAY)
        box(s, x+.38, 10.43, 11.08, .61, fill, None, True)
        text(s, status, x+.53, 10.49, 10.78, .5, 24, col, True)
    box(s, 1.1, 12.05, 24.4, 1.0, LIGHT, None, True)
    text(s, '温度による予測を広げ、実機との差を星観測で補う。',
         1.45, 12.26, 23.7, .65, 32, NAVY, True)
    text(s, '前回までの成果はICSOの数値評価。軌道上適応の実証結果ではない。',
         1.1, 13.55, 21.0, .5, 20, GRAY)
    notes(s, '従来のICSOでは単一の簡略箱型モデルで固定係数の予測と簡略PATを評価した。\n'
          '今回は、構造・配置・照射などへの適用範囲と、解析と実機の不一致への対処という二つの問いを扱う。\n'
          'STT–CCD星観測による適応補正の新規数値結果は未取得。\n'
          '出典：docs/research_notes/stt_ccd_calibration/chapters/01_background.typ、261213_取付面温度差を用いた切片なし熱LOS予測の一般化.md。')
    made.append(s)

    # 3. Scope: mechanical proxy vs the total optical alignment.
    s = page(prs, '熱変形は初期指向をずらす。そのうち何を解析しているか', '予測対象の定義', 3)
    text(s, '初期指向誤差を構成する要素', 1.1, 3.36, 9.0, .6, 28, GRAY)
    for x, w, label, active in [(10.1,3.4,'軌道予測',False), (13.8,3.4,'姿勢決定',False),
                                 (17.5,3.4,'取付け',False),(21.2,4.3,'熱変形',True)]:
        box(s, x, 3.28, w, .78, LIGHT if active else WHITE, BLUE if active else BORDER, True)
        text(s, label, x+.1, 3.42, w-.2, .48, 25, BLUE if active else GRAY, active,
             align=PP_ALIGN.CENTER)
    text(s, '熱変形によるずれが伝わる経路', 1.1, 4.65, 17, .65, 31, NAVY, True)
    box(s, 6.7, 5.65, 13.25, 3.28, LIGHT, BLUE, True)
    text(s, '今回のFEM予測対象：衛星バスを介した相対変形',
         7.05, 5.95, 12.55, .6, 27, BLUE, True, align=PP_ALIGN.CENTER)
    node_y = 6.9
    for x, w, label, active in [(1.1,4.4,'STT\n光学基準',False),
                              (7.1,5.0,'STT\n機械取付基準',True),
                              (14.55,5.0,'LCT\n機械取付基準',True),
                              (21.3,4.2,'送信光軸\n（Tx）',False)]:
        box(s, x, node_y, w, 1.6, WHITE, BLUE if active else BORDER, True)
        text(s, label, x+.1, node_y+.18, w-.2, 1.32, 29,
             NAVY if active else GRAY, active, align=PP_ALIGN.CENTER)
    for a,b,label,col in [(5.55,6.95,'STT内部',GRAY),
                           (12.2,14.45,'衛星バス',BLUE),
                           (19.65,21.2,'LCT内部',GRAY)]:
        line(s,a,7.7,b,7.7,col,2.3,True)
        text(s,label,(a+b)/2-1.15,9.13,2.3,.5,22,col,False,align=PP_ALIGN.CENTER)
    # The same mechanical rotations are expressed in a common reference frame.
    text(s, '今回計算する量', 1.1, 10.18, 6.0, .7, 31, BLUE, True)
    text(s, 'LCT取付基準の回転 − STT取付基準の回転',
         7.1, 10.19, 18.4, .75, 32, NAVY, True)
    text(s, '→ 遠方場LOSの2成分（θx・θy）として表す',
         7.1, 11.15, 18.4, .7, 30, NAVY)
    box(s, 1.1, 12.27, 24.4, .85, PALE_ORANGE, None, True)
    text(s, '機器内部を含む総光学誤差とは区別する。並進の寄与は今回の予測対象に含めない。',
         1.38, 12.44, 23.84, .55, 25, ORANGE)
    notes(s, '図は機械支持・光学基準間の誤差経路を示す模式図で、光の伝搬経路ではない。\n'
          'FEMの教師量は代表節点のLCT−STT回転による遠方場の方向変化であり、光学真値そのものではない。\n'
          '回転は共通座標にそろえて差を取り、LOSに直交する平面へ投影する。CSVのθx・θyは回転ベクトルのx/yそのものではない。\n'
          '遠方での並進寄与を扱う場合はリンク距離で割る別項が必要。\n'
          '出典：docs/research_notes/stt_ccd_calibration/chapters/04_formulation.typ。')
    made.append(s)

    # 4. Comparable editable schematics, with the structural confound stated.
    s = page(prs, '簡略バスから、内部構造・機器配置の異なるモデルへ広げる', '解析モデルの拡張', 4)
    text(s, '手作業モデルを出発点に、内部構造とSTT/LCT配置を変えたモデルで検証する。',
         1.1, 3.35, 24.4, .7, 29)
    text(s, '模式図：外板の一部を省略。機器位置・寸法は簡略化。',
         1.1, 4.08, 24.4, .4, 18, GRAY, align=PP_ALIGN.RIGHT)
    columns = [(1.1, '出発点', '手作業モデル', False, False,
                'STT：PZ ／ LCT：MZ', '内部パネルなし', 'ICSOで用いた簡略バス'),
               (9.45, '拡張するモデル ①', '対向面：internal_zy_c1', True, False,
                'STT：PZ ／ LCT：MZ', '内部パネル・リブあり', '追加機器：BAT / OBC / TX / RW / GYRO'),
               (17.8, '拡張するモデル ②', '隣接面：stt_px', False, True,
                'STT：PX ／ LCT：MZ', '内部パネルなし', 'STTを隣接する面へ移す')]
    for x, stage, title, internal, adjacent, mounts, panels, desc in columns:
        box(s, x, 4.55, 7.7, 9.05, WHITE, BORDER, True)
        text(s, stage, x+.3, 4.79, 7.1, .48, 23, BLUE, True)
        text(s, title, x+.3, 5.43, 7.1, .6, 28, NAVY, True)
        cube(s, x+1.32, 7.18, internal, adjacent)
        text(s, mounts, x+.3, 11.86, 7.1, .55, 26, NAVY, True, align=PP_ALIGN.CENTER)
        text(s, panels, x+.3, 12.55, 7.1, .52, 25, TEAL if internal else GRAY,
             align=PP_ALIGN.CENTER)
        text(s, desc, x+.12, 13.17, 7.46, .48, 18, GRAY, align=PP_ALIGN.CENTER)
    # Draw the cross-model message in an unobtrusive footer, above page numbers.
    text(s, '構成ごとに係数を同定。配置以外の構造も異なるため、配置だけの効果の比較とはしない。',
         1.1, 14.05, 21.6, .6, 23, BLUE)
    notes(s, '模式図：外板の一部を省略し、機器位置・寸法を簡略化している。色はSTT：青、LCT：橙、内部構造：緑。\n'
          '手作業モデルはPZにSTT、MZにLCTを配置し、内部パネルを持たない。\n'
          'internal_zy_c1は内部隔壁とYリブ、および5個の追加熱ソリッドを持つ。追加熱ソリッドは構造の板ではない。\n'
          'stt_pxは内部パネルなしで、STTがPX、LCTがMZ。\n'
          '対向面と隣接面では配置と内部構造がともに異なるため、配置の効果だけを切り出した比較ではない。\n'
          '構成ごとに係数を再同定し、温度特徴量の選び方の適用範囲を調べる。\n'
          '出典：inputs/spacecraft_models/stt_px.yaml、internal_zy_c1.yaml、docs/research_notes/261210_内部パネルによる熱LOS振れ幅の減少.md。')
    made.append(s)

    # New four slides replace only the first four physical pages.
    new_ids = list(prs.slides._sldIdLst)[-4:]
    for el in list(prs.slides._sldIdLst):
        prs.slides._sldIdLst.remove(el)
    for el in new_ids + original_ids[4:]:
        prs.slides._sldIdLst.append(el)
    for el in original_ids[:4]:
        prs.part.drop_rel(el.rId)
    candidate = HERE / 'first4_candidate_full.pptx'
    prs.save(candidate)
    # Review copy containing exactly the four requested slides.
    preview = Presentation(candidate)
    for el in list(preview.slides._sldIdLst)[4:]:
        preview.slides._sldIdLst.remove(el)
        preview.part.drop_rel(el.rId)
    preview.save(HERE / 'first4_preview.pptx')
    check = Presentation(candidate)
    assert len(check.slides) == len(original_ids)
    from lxml import etree
    for old, new in zip(original_tail_xml, list(check.slides)[4:]):
        assert etree.tostring(old) == etree.tostring(new._element)
    for slide in list(check.slides)[:4]:
        assert slide.notes_slide.notes_text_frame.text.strip()
        for sh in slide.shapes:
            assert sh.left >= 0 and sh.top >= 0, sh.name
            assert sh.left+sh.width <= check.slide_width + I(.02), sh.name
            assert sh.top+sh.height <= check.slide_height + I(.02), sh.name
    print('Candidate:', candidate)
    print('Four requested slides created. Existing pages 5–25 preserved; notes and bounds checked.')


if __name__ == '__main__':
    main()
