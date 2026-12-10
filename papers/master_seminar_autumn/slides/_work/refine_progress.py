from add_progress_slides import *

p=Presentation(SOURCE)
for s in [p.slides[22],p.slides[23]]:
    title=s.shapes[1]
    title.left=I(1.61); title.top=I(1.9167); title.width=I(23.89)

s=p.slides[23]
for sh in s.shapes:
    if sh.has_text_frame and sh.text.startswith('それぞれの星観測から'):
        replace(sh,'星観測による\n相対アライメント\nの推定')
        # Use native text generation to retain deliberate line breaks and ample bounds.
        sh.text_frame.clear()
        for idx,content in enumerate(['星観測による','相対アライメント','の推定']):
            para=sh.text_frame.paragraphs[0] if idx==0 else sh.text_frame.add_paragraph()
            para.text=content; para.space_after=Pt(8)
            for r in para.runs:
                r.font.name='Meiryo'; r.font.size=Pt(24); r.font.color.rgb=RGBColor.from_string(BLUE)
        sh.left=I(10.65); sh.width=I(3.5); sh.height=I(1.95)
    if sh.shape_type==9:
        # Relocate the dashed three-segment observation bracket clear of its label.
        if abs(sh.left/I(1)-8.0)<.01 and abs(sh.top/I(1)-5.08)<.01 and sh.width>I(4): sh.width=I(6.25)
        elif abs(sh.left/I(1)-12.65)<.01 and sh.height>I(4): sh.left=I(14.25)
        elif abs(sh.top/I(1)-9.83)<.01 and sh.width>I(2): sh.width=I(4.25)

ns='{http://schemas.openxmlformats.org/drawingml/2006/main}'
for sh in p.slides[-1].shapes:
    if not sh.has_text_frame: continue
    for para in sh.text_frame.paragraphs:
        end=para._p.find(ns+'endParaRPr')
        if end is not None:
            para._p.remove(end); para._p.append(end)

buf=BytesIO(); p.save(buf); buf.seek(0)
targets={'ppt/slides/slide23.xml','ppt/slides/slide24.xml','ppt/slides/slide25.xml'}
mapping={'ppt/slides/slide23.xml':'ppt/slides/slide25.xml',
         'ppt/slides/slide24.xml':'ppt/slides/slide23.xml',
         'ppt/slides/slide25.xml':'ppt/slides/slide24.xml'}
with ZipFile(SOURCE) as old, ZipFile(buf) as generated:
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        for info in old.infolist(): z.writestr(info,generated.read(mapping[info.filename]) if info.filename in targets else old.read(info.filename))
SOURCE.write_bytes(out.getvalue())
print('Refined three summary-section slides.')
