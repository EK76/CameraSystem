import cv2
import os
import time
import datetime
import mysql.connector
import shutil
import threading
import sys
from gpiozero import MotionSensor
from gpiozero import LED
from gpiozero import Button
import mysql.connector, sys
from mysql.connector import Error
from mysql.connector import errorcode
import smtplib 
from rclone_python import rclone
from rclone_python.remote_types import RemoteTypes
from luma.core.interface.serial import i2c
from luma.core.render import canvas
from luma.oled.device import sh1106
import json
import paho.mqtt.client as mqtt
import signal


BROKER = "localhost"
TOPIC = "zigbee2mqtt/wirelessmotion1"

def on_connect(client, userdata, flags, rc, properties=None):
    print("Connected")
    client.subscribe(TOPIC)

def recordVideoThread(deviceText, checkLeds):
    try:
        recordVideo(deviceText, checkLeds)
    finally:
        recordingLock.release()


def on_message(client, userdata, msg):
    payload = json.loads(msg.payload.decode())
    if motionChoice3 != 1:
        return
    if payload.get("occupancy") != True:
        return

    print("MOTION DETECTED")

    if lamp1 == 1 or lamp1 == 2:
        print(datetime.datetime.now(), "PUBLISHING ON")
        client.publish(
            "zigbee2mqtt/wirelesslamp1/set",
            '{"state":"ON"}'
        )

    if not recordingLock.acquire(blocking=False):
        print("Recording already in progress")
        return

    print("Motion on wireless sensor 3.")

    oledinfo("THE WIRELESS MOTION 3","WAS TRIGGERED","", "")
    checkLeds = addmysqlrecord("Motion detected on wireless sensor 3.","0")
    deviceText = "Wireless motion 3"

    threading.Thread(
        target=recordVideoThread,
        args=(deviceText, checkLeds),
        daemon=True
    ).start()

def recordVideo(deviceText, checkLeds):
  print("Recording feed.")
  now = datetime.datetime.now()
  datefolder = now.strftime("%Y_%m_%d")
  timefile = now.strftime("%H_%M_%S")
  createfolder = "/media/usbdrive/camerasystem/"+datefolder
  createfolder2 = "/home/camerauser/gdrive/Recordings/"+datefolder
  checkfolder = os.path.isdir(createfolder)
  checkfolder2 = os.path.isdir(createfolder2)
  createVideo1 = True
  createVideo2 = True
  checkEmail = True
  cameraCheck = False

  if camera1 == 1:
    stream = cv2.VideoCapture(0)
    if not stream.isOpened():
      cameraCheck =True
      addmysqlrecord("Camera 1 is not working.","2")
      oledinfo("CAMERA1", "IS NOT WORKING.", "","")
      checkEmail = sendEmail("Camera 1 is not working.",cameraCheck)
      setText = ""
      createVideo1 = False 
  if camera2 == 1:
    stream2 = cv2.VideoCapture(2)
    if not stream2.isOpened():
      cameraCheck = True
      addmysqlrecord("Camera 2 is not working.","2")
      oledinfo("CAMERA2", "IS NOT WORKING.", "","")
      checkEmail = sendEmail("Camera 2 is not working.",cameraCheck)
      setText2 = ""
      createVideo2 = False 
   
  if createVideo1 == False or createVideo2 == False or checkLeds == False or checkEmail == False:
    greenLed1.off()
    redLed1.on()
  else:
    greenLed1.on()
    redLed1.off()

  if createVideo1 == False and createVideo2 == False:
    oledinfo("BOTH CAMERAS", "ARE NOT WORKING.", "","")
    cameraCheck = True
     
  if createVideo1 == True:
    if not os.path.isdir("/media/usbdrive/camerasystem/"+datefolder+"/camera1"):
      os.makedirs(os.path.join("/media/usbdrive/camerasystem/"+datefolder+"/", "camera1"),mode=0o777)
      print ("Camera 1 created.")

    if camera1 == 1:
      frame_width = int(stream.get(cv2.CAP_PROP_FRAME_WIDTH))
      frame_height = int(stream.get(cv2.CAP_PROP_FRAME_HEIGHT))
      fourcc = cv2.VideoWriter_fourcc(*'mp4v')
      fourcc = cv2.VideoWriter_fourcc(*'mp4v')
      output = cv2.VideoWriter(createfolder + '/camera1/video_' + str(timefile) + '.mp4', fourcc, 15.0, (frame_width, frame_height))

  if createVideo2 == True:
    if not os.path.isdir("/media/usbdrive/camerasystem/"+datefolder+"/camera2"):
      os.makedirs(os.path.join("/media/usbdrive/camerasystem/"+datefolder+"/", "camera2"), mode=0o777)
      print ("Camera 2 created.")

    if camera2 == 1:
      frame_width2 = int(stream2.get(cv2.CAP_PROP_FRAME_WIDTH))
      frame_height2 = int(stream2.get(cv2.CAP_PROP_FRAME_HEIGHT))
      fourcc2 = cv2.VideoWriter_fourcc(*'mp4v')
      fourcc2 = cv2.VideoWriter_fourcc(*'mp4v')
      output2 = cv2.VideoWriter(createfolder + '/camera2/video_' + str(timefile) + '.mp4', fourcc2, 15.0, (frame_width2, frame_height2))

  startTime = time.time()
  print("Enabled: ")
  while(int(time.time() - startTime) < recordingTime):
    if createVideo1 == True:
      if camera1 == 1:
        try:
          if not stream.isOpened():
            raise RuntimeError("Could not open camera")
          ret, frame = stream.read()
          if not ret:
            raise RuntimeError("Could not read frame from camera")
          output.write(frame)
        except Exception as e:
          print(f"Camera 1 error: {e}")
    
    if createVideo2 == True:    
      if camera2 == 1:
        try:
          if not stream2.isOpened():
            raise RuntimeError("Could not open camera")
          ret2, frame2 = stream2.read()
          if not ret2:
            raise RuntimeError("Could not read frame from camera")
          output2.write(frame2)
        except Exception as e:
          print(f"Camera 2 error: {e}")
  
  if createVideo1 == True:
    if camera1 == 1:
      setText = "Camera 1 "
      output.release()
      cameraText1 = "'" + datefolder + "/camera1/video_" + str(timefile) + "'"
    else:
      setText = ""
  
  if createVideo2 == True:
    if camera2 == 1:
      setText2 = "Camera 2 "
      output2.release()
      cameraText2 = "'" + datefolder + "/camera2/video_" + str(timefile) + "'"
    else:
      setText2 = ""  
  
  if enableDrive == 'True':
    print("Uploading to GDrive.")
    if not os.path.isdir(createfolder2 + "/camera1"):
      os.makedirs(createfolder2+"/camera1", mode=0o777)
      print ("Cloud Camera 1 created.")

    if not os.path.isdir(createfolder2 + "/camera2"):
      os.makedirs(createfolder2+"/camera2", mode=0o777)
      print ("Cloud Camera 2 created.")
    
    if createVideo1 == True:
      if camera1 == 1:
        copyfrom = createfolder + "/camera1/video_" + str(timefile) +".mp4"
        try:
          rclone.copy(copyfrom, createfolder2 + "/camera1")
        except:
          greenLed1.off()
          redLed1.on()
          addmysqlrecord("Camera 1 cloud share error.", "2")
          oledinfo("CAMERA1", "CLOUD SHARE ERROR.", "","")
          checkEmail = sendEmail("Camera 1 cloud share error.", cameraCheck)
    if createVideo2 == True:
      if camera2 == 1:
        copyfrom2 = createfolder + "/camera2/video_" + str(timefile) +".mp4"
        try:
          rclone.copy(copyfrom2, createfolder2 + "/camera2")
        except:
          greenLed1.off()
          redLed1.on()
          addmysqlrecord("Camera 2 cloud share error.", "2")
          oledinfo("CAMERA2", "CLOUD SHARE ERROR.", "","")
          checkEmail = sendEmail("Camera 2 cloud share error.", cameraCheck)
    print("GDrive: " + createfolder2 + "/video_" + str(timefile) +".mp4")    
  setText3 = setText + setText2 + "were detected with " + deviceText + "."
  print(setText3)
  code = 0
  if setText == ""  and setText2 == "":
    setText3 = "The cameras are either broken or disabled."
    code = 2
    print(setText3)
  addmysqlrecord(setText3,code)
  checkEmail = sendEmail(setText3, cameraCheck) 
  if cameraCheck == True:
    greenLed1.off()
    redLed1.on()
    print("Camera error. Sending email.")
  
  if camera1 == 1:
    stream.release()
  if camera2 == 1:
    stream2.release()  
  if lamp1 == 2:
    client.publish(
      "zigbee2mqtt/wirelesslamp1/set",
      '{"state":"OFF"}'
    )
  print("Recording done.")


def sendEmail(infoText, cameraCheck):
  checkDatabase = True
  if enableEmail == 'True':
    try:
      with smtplib.SMTP('smtp.gmail.com', 587) as server:
        server.starttls()
        server.login(username, password)
        message = f'Subject: Camera alert\n\n{infoText}'
        server.sendmail(username, sendAdress, message)
        checkEmail = True
    except Exception as e:
      if cameraCheck == False:
        oledinfo("FAILED TO SEND EMAIL", "","","")
        addmysqlrecord("Failed to send email.", "2")
              
      print(f"Failed to send email2: {e}")
      checkEmail = False
      redLed1.on()
      greenLed1.off()
    return checkEmail

def motionShow1():
  if motionChoice1 == 1:
    if lamp1 == 1 or lamp1 == 2:
      client.publish(
        "zigbee2mqtt/wirelesslamp1/set",
        '{"state":"ON"}'
      )

    if not recordingLock.acquire(blocking=False):
      return
    try:
      print("Motion on sensor 1.")
      oledinfo("THE MOTION 1","WAS TRIGGED.","","")
      checkLeds = addmysqlrecord("Motion detected on sensor 1.","0" )
      deviceText = "Motion 1"
      recordVideo(deviceText, checkLeds)
    finally:
      recordingLock.release()

def motionShow2():
  if motionChoice2 == 1:
    if lamp1 == 1 or lamp1 == 2:
      client.publish(
        "zigbee2mqtt/wirelesslamp1/set",
        '{"state":"ON"}'
      )
    if not recordingLock.acquire(blocking=False):
      return
    try:  
      print("Motion on sensor 2.")
      oledinfo("THE MOTION 2","WAS TRIGGED", "","")
      checkLeds = addmysqlrecord("Motion detected on sensor 2.","0")
      deviceText = "Motion 2"
      recordVideo(deviceText, checkLeds)
    finally:
      recordingLock.release()

def doorStatus():
  if lamp1 == 1 or lamp1 == 2:
    client.publish(
      "zigbee2mqtt/wirelesslamp1/set",
      '{"state":"ON"}'
    )

  if detectChoice == 1:
    if not recordingLock.acquire(blocking=False):
      return
    try:  
      print ("Door is opened!") 
      oledinfo("THE DOOR SWITCH ", "WITH DETECTION 1", "","")
      checkLeds = addmysqlrecord("The door was opened with detection 1.", "0")
      deviceText = "Detection 1"
      recordVideo(deviceText, checkLeds)
    finally:
      recordingLock.release()  

def oledinfo(row1, row2, row3, row4):
  now = datetime.datetime.now()
  row4 = now.strftime("%d-%m-%Y  %H:%M:%S")
  with canvas(device) as draw:
    draw.rectangle(device.bounding_box, outline="white", fill="black")
    draw.text((5, 10), row1, fill="white")
    draw.text((5, 22), row2, fill="white")
    draw.text((5, 34), row3, fill="white")
    draw.text((5, 46), row4, fill="white")

def addmysqlrecord(info, code):
  try:
    connection = mysql.connector.connect(**config)
    cursor = connection.cursor()
    query = "insert into cameralogs (logtext, infocode) VALUES (%s, %s)"
    cursor.execute(query, (info, code))
    connection.commit()
    greenLed1.on()
    redLed1.off()
    checkLeds = True
    print(f"Record inserted successfully into table cameralogs with info: {info}")
  except mysql.connector.Error as e:
    greenLed1.off()
    redLed1.on()
    print(f"Database error: {e}")
    oledinfo("DATABASE ERROR", "","","")
    if (not info == "Failed to send email."):
      print("Database error. Sending email.")
      sendEmail("Database error.", False)
    checkLeds = False
  except Exception as e:
    connection.rollback()
    greenLed1.off()
    redLed1.on()
    print(f"Database error: {e}")
    oledinfo("DATABASE ERROR", "","")
    if (not info == "Failed to send email."):
      sendEmail("Database error.", False)
    checkLeds = False
  finally:
    return checkLeds
    try:
      cursor.close()
    except:
      pass

def cleanup(signum, frame):
    print("Closing program and cleaning up resources.")

    try:
        device.cleanup()
    except Exception as e:
        print(e)

    try:
        redLed1.off()
        greenLed1.off()
        motionLed1.off()
        motionLed2.off()
        detectLed1.off()
    except Exception as e:
        GPIO.cleanup()
    except Exception as e:
        print(e)
        
    sys.exit(0)

signal.signal(signal.SIGTERM, cleanup)
signal.signal(signal.SIGINT, cleanup)

try:
  serial = i2c(port=1, address=0x3C)
  device = sh1106(serial, width=128, height=64, rotate=0)
  recordingLock = threading.Lock()
  motionSensor1 = MotionSensor(12)
  motionSensor2 = MotionSensor(16)
  statusOpen = Button(5,pull_up = True,bounce_time= 0.2)
  motionLed1 = LED(23) 
  motionLed2 = LED(24)
  detectLed1 = LED(21)
  redLed1 = LED(17)
  greenLed1 = LED(27)
  redLed1.off()
  greenLed1.on()
  username = 'ken.ekholm76@gmail.com'
  password = os.environ["googlemessage"]
  count = 0

  config = {
    'host':'localhost',
    'user':'loguser',
    'password':os.getenv("sqlpass"),
    'database':'camerasystem' 
  }
  try:
    connection = mysql.connector.connect(**config)
    cursor = connection.cursor()
    query = "select * from settings where id = 1"
    cursor.execute(query)
    row = cursor.fetchone()
    enableEmail = row[1]
    enableDrive = row[2]
    sendAdress = row[3]
    recordingTime = row[4]
    motionChoice2 = row[7]
    detectChoice = row[8]
    motionChoice1 = row[9]
    camera1 = row[10]
    camera2 = row[11]
    motionChoice3 = row[12]
    lamp1 = row[13]
    
    connection.commit()
    cursor.close()
  except mysql.connector.Error as e:
    print(f"Database error.")
    greenLed1.off()
    redLed1.on()
    oledinfo("DATABASE ERROR","", "","")
    enableEmail = True
    sendEmail("Database error.", True)
    time.sleep(5)
    sys.exit(0)

  if detectChoice == 1:
    detectLed1.on()
  else:
    detectLed1.off()
  
  if motionChoice1 == 1:
    motionLed2.on()
    print("ON")
  else:
    motionLed2.off()
    print("OFF")

  if motionChoice2 == 1:
    motionLed1.on()
  else:
    motionLed1.off()

  oledinfo("Cameradevice", "version 3.41", "Ken Ekholm", "Copyright 2026")
  addmysqlrecord("Camera device started.", "0")

  client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
  client.on_connect = on_connect
  client.on_message = on_message
  client.connect(BROKER, 1883)
  client.loop_start()
  
  while True:
    statusOpen.when_released = doorStatus
    motionSensor1.when_motion = motionShow1
    motionSensor2.when_motion = motionShow2

  

except KeyboardInterrupt:
    print("Exit!")
  