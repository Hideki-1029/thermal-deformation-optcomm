from zipfile import ZipFile
from lxml import etree as E
from posixpath import normpath
z=ZipFile('before_native_math.pptx')
rels={e.get('Id'):normpath('ppt/'+e.get('Target')) for e in E.fromstring(z.read('ppt/_rels/presentation.xml.rels'))}
paths=[rels[list(e.attrib.values())[-1]] for e in E.fromstring(z.read('ppt/presentation.xml')).find('{*}sldIdLst')]
ns=dict(m='http://schemas.openxmlformats.org/officeDocument/2006/math',a14='http://schemas.microsoft.com/office/drawing/2010/main',a='http://schemas.openxmlformats.org/drawingml/2006/main')
nav='082B52';blue='1B74AA';purple='8653B6';green='008574';gray='4C5A68';orange='BC5719'
def style():
 return f'<a:rPr lang="en-US" sz="{size*100}"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill><a:latin typeface="Cambria Math"/></a:rPr>'
def r(v):
 return '<m:r>'+style()+'<m:t>'+v+'</m:t></m:r>'
def ctrl():
 return '<m:ctrlPr>'+style()+'</m:ctrlPr>'
def sub(b,s):
 return '<m:sSub><m:sSubPr>'+ctrl()+'</m:sSubPr><m:e>'+b+'</m:e><m:sub>'+r(s)+'</m:sub></m:sSub>'
def hat(v):
 return '<m:acc><m:accPr><m:chr m:val="̂"/>'+ctrl()+'</m:accPr><m:e>'+r(v)+'</m:e></m:acc>'
def expr(v,c=nav):
 global color
 color=c
 out=''
 for t in v.split():
  b,_,s=t.partition('_')
  t1=hat(b[1:]) if b.startswith('^') else r(b)
  out+=sub(t1,s) if s else t1
 return out
def eq(i,sz,func,align='l'):
 global size,color
 size=sz;color=nav
 sp=sh[i];body=sp.find('{*}txBody')
 for p in body.findall('{*}p'):body.remove(p)
 body.find('{*}bodyPr').set('anchor','ctr')
 xml=f'<a:p xmlns:a="{ns["a"]}" xmlns:m="{ns["m"]}" xmlns:a14="{ns["a14"]}"><a:pPr algn="{align}"/><a14:m><m:oMathPara><m:oMathParaPr><m:jc m:val="{"center" if align=="ctr" else "left"}"/></m:oMathParaPr><m:oMath>{func()}</m:oMath></m:oMathPara></a14:m><a:endParaRPr sz="{sz*100}"/></a:p>'
 body.append(E.fromstring(xml))
def txt(i,v):
 ts=sh[i].findall('.//{*}t');ts[0].text=v
 for t in ts[1:]:t.text=''
def move(i,y,h):
 x=sh[i].find('.//{*}xfrm');x.find('{*}off').set('y',str(round(y*914400)));x.find('{*}ext').set('cy',str(round(h*914400)))
def total():
 return '<m:nary><m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="subSup"/>'+ctrl()+'</m:naryPr><m:sub>'+r('j=1')+'</m:sub><m:sup>'+r('7')+'</m:sup><m:e>'+expr('k_j I_j',gray)+'</m:e></m:nary>'
def minimum():
 return '<m:limLow><m:limLowPr>'+ctrl()+'</m:limLowPr><m:e>'+r('arg min')+'</m:e><m:lim>'+r('β')+'</m:lim></m:limLow>'
changes={}
for page in range(5,9):
 path=paths[page-1];root=E.fromstring(z.read(path))
 sh={int(s.find('.//{*}cNvPr').get('id')):s for s in root.find('{*}cSld').find('{*}spTree') if s.tag.endswith('}sp')}
 if page==5:
  eq(10,40,lambda:expr('^θ_dom (t) =')+expr('a(s) ΔT_s (t)',orange)+expr('+ b_dom (s,I)'))
  eq(11,40,lambda:expr('^θ_nd (t) = b_nd (s,I)'))
  eq(14,32,lambda:expr('b_q (s,I) = b_0,q (s) + g_q (s)')+expr('[ k_q,P I_PROP + k_q,C I_PCDU ]',gray))
  txt(6,'基本モデルの2軸を予測　｜　±Y面に直射する場合、支配軸は y、非支配軸は x')
  txt(15,'q は dom（支配軸）または nd（非支配軸）　／　I：推進系・電源制御器のON/OFF（1/0）')
  txt(23,'発熱項は y 成分だけに加える。±Y面直射では支配軸、±X面直射では非支配軸の g を1とし、他方は0とする。')
  txt(25,'±Y面直射では、照射面に応じて温度差の向きと係数を切り替え、y 成分を予測する。')
 if page==6:
  txt(6,'±Y面直射での y 成分に注目　｜　内部構造・機器追加モデルでは、照射面によらず同じ係数を使う')
  move(5,3.23,2.6);move(6,3.31,.5);move(7,3.73,1.48);move(8,5.3,.45);move(9,5.98,.5);move(10,6.63,.6)
  eq(7,38,lambda:expr('^θ_y =')+expr('a ΔT_y',blue)+expr('+ c R_y',purple)+expr('+ d ΔT_m',green)+expr('+',gray)+total(),'ctr')
  txt(9,'ΔTᵧ ＝ PY面の中央温度 − MY面の中央温度（向きを固定）　／　Iⱼ は機器 j のONで1、OFFで0')
  txt(10,'従来の太陽面別の切片をなくし、内部リブとSTT取付面の温度分布を次の2項で表す。')
  txt(12,'① 内部リブの温度偏差 Rᵧ')
  for i,v,c in [(21,'R_y',purple),(22,'T_rib',purple),(23,'T_MY',blue),(24,'T_PY',blue),(36,'T_+',green),(37,'T_−',green)]:
   eq(i,25,lambda:expr(v,c),'ctr')
  eq(26,31,lambda:expr('R_y = T_rib',purple)+expr('− [(1−λ) T_MY + λ T_PY ]'),'ctr')
  eq(39,32,lambda:expr('ΔT_m = T_+ − T_−',green),'ctr')
  txt(40,'STT取付面の＋y側と−y側で測った温度の差')
 if page==7:
  txt(11,'X の各行に温度差3個と発熱状態7個を並べ、同時刻のFEM値と組にする')
  move(13,8.79,1.02);move(14,9.98,.6);eq(13,33,lambda:expr('^β =')+minimum()+expr('‖ Xβ − y_FEM ‖²'))
  eq(14,29,lambda:expr('β = (a,c,d, k_1 ,…, k_7 )ᵀ',blue))
  txt(24,'内部リブ温度偏差')
 if page==8:
  for e in root.findall('.//{*}AlternateContent'):
   if e.find('.//{*}cNvPr').get('id') in ('39','40','41','42','43','44','45','46'):e.getparent().remove(e)
  txt(62,'外板感度 a への影響　｜　上の精度評価とは別に、同じ4条件で構造と温度入力を比較')
  txt(77,'外板間温度差 ＋ リブ温度偏差')
  txt(81,'リブの温度偏差を加えると、外板感度 a は −28.41 から −29.03 µrad/K へ変わり、リブなしの値に近づく。')
 changes[path]=E.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
 print(path,len(root.findall('.//{*}oMath')))
with ZipFile('native_math.pptx','w') as out:
 for item in z.infolist():out.writestr(item,changes.get(item.filename,z.read(item)))


