from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
import pymupdf as fitz,math
d=Path(__file__).resolve().parent
for n,f in [('r','segoeui'),('b','segoeuib'),('m','consolab')]:
 fm.registerFont(TTFont(n,'C:/Windows/Fonts/'+f+'.ttf'))
W,H=1760,1110
pdf=d/'Angithi-Architecture.pdf'
c=Canvas(str(pdf),pagesize=(W,H))
c.setTitle('Angithi Guardian | System architecture')
ink='#122839'; muted='#435C6D'; line='#436278'; bg='#F3F6F8'; white='#FFFFFF'
teal='#00766C';blue='#2158AF';orange='#AB4C08';violet='#703CAC';pink='#A82E60';red='#B63B26'
X=[60,400,740,1080,1420]; Y=[214,479,744]; w=280; h=180
def rect(x,y,a,b,col,rad=0,border=None):
 c.setFillColor(HexColor(col)); c.setLineWidth(1.4)
 if border:c.setStrokeColor(HexColor(border))
 c.roundRect(x,H-y-b,a,b,rad,fill=1,stroke=int(bool(border)))
def text(x,y,t,s=18,f='r',col=ink,align='left',cap=0):
 while cap and fm.stringWidth(t,f,s)>cap:s-=.25
 if s<14:print('small',t,s)
 c.setFont(f,s);c.setFillColor(HexColor(col))
 {'left':c.drawString,'mid':c.drawCentredString,'end':c.drawRightString}[align](x,H-y,t)
def path(points,col=line,weight=2.5,arrow=False,both=False):
 c.setStrokeColor(HexColor(col));c.setLineWidth(weight);c.setLineJoin(1);c.setLineCap(1)
 p=c.beginPath();p.moveTo(points[0][0],H-points[0][1])
 for x,y in points[1:]:p.lineTo(x,H-y)
 c.drawPath(p)
 def tip(a,b):
  x,y=b;ang=math.atan2(y-a[1],x-a[0])
  p=c.beginPath();p.moveTo(x,H-y)
  for t in [-.46,.46]:p.lineTo(x-13*math.cos(ang+t),H-y+13*math.sin(ang+t))
  p.close();c.setFillColor(HexColor(col));c.drawPath(p,fill=1,stroke=0)
 if arrow:tip(*points[-2:])
 if both:tip(points[1],points[0])
def icon(x,y,k,col):
 rect(x,y,42,42,col,10)
 def l(*points):path([(x+a,y+b) for a,b in points],white,2.1)
 def o(a,b,r):c.setLineWidth(2);c.setStrokeColor(HexColor(white));c.circle(x+a,H-y-b,r)
 if k=='chip':
  l((12,12),(30,12),(30,30),(12,30),(12,12))
  for i in [16,21,26]:
   for j,z in [(8,12),(30,34)]:l((i,j),(i,z));l((j,i),(z,i))
  l((18,18),(24,18),(24,24),(18,24),(18,18))
 elif k=='db':
  for a in [12,21,29]:
   c.setStrokeColor(HexColor(white));c.setLineWidth(2);c.ellipse(x+10,H-y-a-4,x+32,H-y-a+4)
  for a in [10,32]:l((a,12),(a,29))
 elif k=='lambda':l((12,9),(17,9),(28,32),(33,32));l((9,32),(19,14))
 elif k=='api':l((15,13),(7,21),(15,29));l((27,13),(35,21),(27,29));l((24,10),(18,32))
 elif k=='device':l((13,7),(29,7),(29,35),(13,35),(13,7));l((19,31),(23,31))
 elif k=='web':l((7,10),(35,10),(35,31),(7,31),(7,10));l((7,16),(35,16));l((12,26),(18,21),(23,25),(30,19))
 elif k=='auth':l((21,7),(33,12),(31,25),(27,31),(21,35),(15,31),(11,25),(9,12),(21,7));l((15,21),(20,26),(27,17))
 elif k=='voice':
  for a,t in enumerate([4,9,14,7,11,4]):l((9+a*5,21-t),(9+a*5,21+t))
 elif k=='clock':o(21,21,13);l((21,12),(21,21),(28,25))
 elif k=='flow':
  l((11,13),(11,28),(28,28));l((11,18),(28,18),(28,13));o(11,10,3);o(28,10,3);o(31,28,3)
 elif k=='radio':
  o(21,21,4)
  for a in [-1,1]:
   l((21+a*8,14),(21+a*11,21),(21+a*8,28));l((21+a*12,10),(21+a*16,21),(21+a*12,32))
 elif k=='check':o(21,21,14);l((13,21),(19,27),(29,15))
 else:l((8,22),(15,22),(19,9),(24,33),(28,22),(34,22))
def card(i,j,color,k,tag,title,*body):
 x,y=X[i],Y[j]
 rect(x,y+3,w,h,'#DEE6EA',14);rect(x,y,w,h,white,14,'#D6E1E6')
 icon(x+15,y+13,k,color)
 text(x+69,y+40,tag,16,'m',color,cap=197)
 text(x+16,y+84,title,23,'b',cap=249)
 for n,s in enumerate(body):text(x+16,y+111+24*n,s,18,'r',muted,cap=249)
def across(i,j,both=False):
 x=X[i]+w;y=Y[j]+90;path([(x+4,y),(x+56,y)],line,2.6,True,both)
def header(num,title,subtitle,lanes):
 rect(0,0,W,H,bg);rect(0,0,W,143,ink)
 text(60,36,'ANGITHI  /  GUARDIAN      •      SYSTEM ARCHITECTURE',18,'m','#82DCD0')
 text(60,91,title,44,'b',white)
 text(60,124,subtitle,20,'r','#D2E1E9')
 text(1700,44,'0%d   /   02'%num,20,'m',white,'end')
 for j,label in enumerate(lanes):
  text(60,Y[j]-20,label,18,'m',muted)
def footer(label,a,b):
 rect(60,962,1640,106,ink,14)
 text(82,1003,label,19,'b','#8AE7D4')
 text(82,1039,a,19,'r',white,cap=1575)
 text(1674,1003,b,18,'m','#F9C579','end',cap=1010)
 text(60,1094,'ANGITHI GUARDIAN    /    WINTERHACKS',15,'m',muted)
 text(1700,1094,'PROTOTYPE ONLY    •    UNCALIBRATED    •    NO LIFE-SAFETY USE',15,'m',muted,'end')
 c.showPage()
header(1,'From the model room to a family phone','Deployed demo   /   AWS Mumbai  ·  ap-south-1      •      The sensor trace is replayed from a file. The dashboard reads real AWS records.',
 ['01   SENSOR & TELEMETRY','02   FAMILY RESPONSE','03   SUPPORTING SERVICES'])
card(0,0,teal,'chip','LOCAL  /  SIMULATED','BenchTwin ESP32','MQ signal → divider → D34','OLED shows raw counts.','D18 drives the vent servo.')
card(1,0,teal,'api','SERIAL FILE  →  MQTT','Python replay bridge','Reads the saved trace.','Selects one value per stage.','Tags each as simulated.')
card(2,0,blue,'radio','MQTT  /  X.509','AWS IoT Core','Authenticates the device.','Accepts QoS 1 telemetry','on the device topic.')
card(3,0,blue,'flow','TOPIC ROUTING','IoT rule','Matches device-001.','Wraps the payload in Base64','and invokes Lambda.')
card(4,0,orange,'lambda','COMPUTE','Ingest Lambda','Checks fields and range.','Calculates the ADC trend.','Rejects duplicate keys.')
for i in range(4):across(i,0)
card(0,1,teal,'device','USER INTERFACE','Family phone','View a room or replay.','Tap “I’m awake” or answer','the simulated call.')
card(1,1,violet,'web','REACT  /  HOSTING','AWS Amplify','Serves the dashboard.','Polls about every 2 s.','Flags stale data after 15 s.')
card(2,1,blue,'api','HTTPS  /  JWT','Amazon API Gateway','Checks the Cognito token.','Routes requests to the','matching Lambda function.')
card(3,1,orange,'lambda','READ  /  RESPOND','Two API Lambdas','GET /readings returns history.','POST /acknowledge saves','the family response.')
card(4,1,blue,'db','PERSISTENCE','Amazon DynamoDB','Device ID + UTC timestamp','Raw value, stage and trend','Seven-day expiry policy')
for i in range(4):across(i,1,True)
path([(1560,398),(1560,475)],blue,2.6,True)
text(1573,441,'Write',16,'b',blue)
rect(379,411,994,49,'#E1EFEE',9)
text(397,442,'HARDWARE OPTION',16,'m',teal)
text(586,442,'MQ-7 on D34 via ESP32 Wi-Fi or USB bridge   •   MQTT with device certificate   •   Field test pending',17,'b',ink,cap=759)
path([(880,410),(880,397)],teal,2,True)
card(0,2,violet,'voice','AUDIO ASSETS','Amazon Polly','Generated Hindi prompts.','The browser plays saved','audio when voice is on.')
card(1,2,violet,'auth','IDENTITY','Amazon Cognito','Signs in family members.','Issues an ID token for','dashboard API requests.')
card(2,2,orange,'lambda','POST /replay','Start Lambda','Checks for recent hardware.','Takes a 65-second lock.','Starts the worker once.')
card(3,2,orange,'lambda','ASYNC WORKER','Replay Lambda','Publishes 49 scripted','samples, one per second,','to the same IoT topic.')
card(4,2,blue,'radio','SECOND INPUT','IoT Core data API','Feeds the rule in row 01.','The Call stage changes the','screen. No calls are placed.')
path([(314,740),(314,692),(468,692),(468,663)],violet,2.6,True)
path([(613,740),(613,663)],violet,2.6,True)
path([(880,663),(880,740)],orange,2.6,True)
text(897,706,'Run the night',16,'b',orange)
across(2,2);across(3,2)
footer('Verified end to end     /     Recorded BenchTwin sweep','The ADC values matched the authenticated API and dashboard. The hosted replay is a separate input using the same storage and response path.','464  BASELINE     →     1426  WATCH     →     2327  ACT')
header(2,'Full-device design and family escalation','Separate target architecture   /   backend/template.yaml      •      The deployed raw-signal demo does not trigger these controls or outbound calls.',
 ['01   DEVICE & DETECTION','02   ESCALATION PATH','03   PARALLEL SERVICES'])
card(0,0,teal,'chip','ROOM HARDWARE','ESP32 controller','Original ZE07 CO design.','Door and flap switches,','acknowledgement button.')
card(1,0,teal,'pulse','OFFLINE CONTROL','Local response','Vent servo, fan, relay,','buzzer and spoken warning.','Runs without Wi-Fi.')
card(2,0,blue,'radio','DEVICE CHANNEL','IoT Core + rule','Receives room telemetry.','Routes events to Lambda.','Shadow carries commands.')
card(3,0,orange,'lambda','STATE & RISK','Ingest Lambda','Updates room state.','Estimates time to danger.','Starts escalation if needed.')
card(4,0,blue,'db','THREE TABLES','Amazon DynamoDB','Readings, household data','and events. Stores contact','order and responses.')
for i in range(4):across(i,0,i==1)
card(0,1,pink,'check','STOP CONDITION','Response recorded','Answered Lambda stores','the keypad response. The','app can stop calls too.')
card(1,1,pink,'device','FAMILY CONTACT','Recipient answers','Press 1 to acknowledge.','Without a response, the','chain tries the next contact.')
card(2,1,pink,'voice','VOICE PROVIDER','Connect + Polly','Amazon Connect places','the outbound call. Polly','speaks the Hindi warning.')
card(3,1,orange,'lambda','CONTACT SELECTION','Escalation Lambda','Selects the next contact.','Checks stored responses.','Reports delivery failures.')
card(4,1,pink,'flow','ORCHESTRATION','AWS Step Functions','Runs call and check tasks.','Waits 120 s before checking.','Stops on response or exhaustion.')
for i in range(4):path([(X[i]+w+56,569),(X[i]+w+4,569)],pink,2.6,True,i==3)
path([(1220,398),(1220,432),(1498,432),(1498,475)],pink,2.6,True)
text(1290,424,'Start workflow',16,'b',pink)
path([(200,663),(200,685),(1728,685),(1728,305),(1704,305)],blue,2.3,True)
text(934,707,'Save response for the next workflow check',16,'b',blue,'mid')
card(0,2,violet,'web','FAMILY CONTROLS','Dashboard + API','Cognito secures API Gateway.','API Lambda serves room data','and requests device actions.')
card(1,2,blue,'flow','COMMAND CHANNEL','IoT Device Shadow','Delivers desired vent, fan,','heater and self-test changes','to the ESP32 in row 01.')
across(0,2)
card(2,2,orange,'clock','SCHEDULED JOBS','EventBridge Scheduler','Schedule Lambda checks','offline rooms, runs self-tests','and sends daily reports.')
card(3,2,pink,'device','OPTIONAL DELIVERY','Push + Telegram','Web Push alerts the family.','Telegram can serve as a','fallback for missed delivery.')
card(4,2,blue,'pulse','OPERATIONS','CloudWatch + SNS','Metrics, logs and alarms.','SNS emails the operator.','X-Ray traces execution.')
footer('Separate trial     /     Twilio Voice','The test call connected and played the trial menu. The project warning and keypad acknowledgement have not been verified through Twilio.','NO LIVE TELEPHONY IN THE DEPLOYED DEMO')
c.save()
with fitz.open(pdf) as doc:
 for i,p in enumerate(doc):
  stem=['demo','full-device'][i]
  p.get_pixmap(matrix=fitz.Matrix(2,2)).save(d/(stem+'.png'))
  p.get_pixmap(matrix=fitz.Matrix(.61,.61)).save(d.parents[1]/'build'/(stem+'-review.png'))
  (d/(stem+'.svg')).write_text(p.get_svg_image(),encoding='utf8')
