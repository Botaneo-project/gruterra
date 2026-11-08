// Prototype de test : activation persistante et essai borné, aucune sortie actionneur.
#include <Arduino.h>
#include <NimBLEDevice.h>
#include <ArduinoJson.h>
#include <LittleFS.h>
#include <Preferences.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <mbedtls/sha256.h>
#include <esp_timer.h>
#include <time.h>

#ifndef GRUTERRA_ESP32_SENSOR
#error "Define GRUTERRA_ESP32_SENSOR for the test sensor before building"
#endif
constexpr char SENSOR[] = GRUTERRA_ESP32_SENSOR;
constexpr unsigned MAX_PENDING = 128;
constexpr uint32_t INTERVAL = 21600;
Preferences prefs;
NimBLEClient *client = nullptr;
String deviceId, bootId, ssid, password, endpoint, token, ca, input;
bool storageReady = false, collecting = false, discardInput = false;
uint64_t nextRead = 0, nextSend = 0;
uint64_t trialUntil = 0, nextAt = 0;
uint32_t attempts = 0, stored = 0, boots = 0;

String randomId() {
  char out[33];
  snprintf(out, sizeof(out), "%08lx%08lx%08lx%08lx", (unsigned long)esp_random(),
           (unsigned long)esp_random(), (unsigned long)esp_random(), (unsigned long)esp_random());
  return String(out);
}
String digest(const String &body) {
  uint8_t bytes[32]; char out[65];
  mbedtls_sha256_ret((const uint8_t *)body.c_str(), body.length(), bytes, 0);
  for (unsigned i=0; i<32; ++i) snprintf(out+i*2, 3, "%02x", bytes[i]);
  return String(out);
}
unsigned pending() {
  unsigned n=0;
  if (!storageReady) return 0;
  File root=LittleFS.open("/");
  for (File f=root.openNextFile(); f; f=root.openNextFile()) {
    if (String(f.name()).endsWith(".json")) ++n;
    f.close();
  }
  return n;
}
void collect() {
  ++attempts; prefs.putUInt("attempts",attempts);
  if (!storageReady || pending()>=MAX_PENDING || LittleFS.totalBytes()-LittleFS.usedBytes()<8192) {
    Serial.println("STORAGE_UNAVAILABLE_OR_FULL"); return;
  }
  if (!client) client=NimBLEDevice::createClient();
  if (!client) { Serial.println("BLE_MEMORY_ERROR"); return; }
  client->setConnectTimeout(15);
  if (!client->connect(NimBLEAddress(SENSOR))) { Serial.println("SENSOR_UNAVAILABLE"); return; }
  auto service=client->getService("00001204-0000-1000-8000-00805f9b34fb");
  auto control=service ? service->getCharacteristic("00001a00-0000-1000-8000-00805f9b34fb") : nullptr;
  auto measure=service ? service->getCharacteristic("00001a01-0000-1000-8000-00805f9b34fb") : nullptr;
  uint8_t cmd[]={0xa0,0x1f};
  if (!control || !measure || !control->writeValue(cmd,2,true)) {
    client->disconnect(); Serial.println("SENSOR_PROTOCOL_ERROR"); return;
  }
  delay(500);
  std::string raw=measure->readValue();
  client->disconnect();
  if (raw.size()<10 || raw.size()>64) { Serial.println("INVALID_MEASUREMENT"); return; }
  const uint8_t *p=(const uint8_t *)raw.data();
  float temperature=(int16_t)(p[0]|(p[1]<<8))/10.0f;
  uint32_t lux=(uint32_t)p[3]|((uint32_t)p[4]<<8)|((uint32_t)p[5]<<16)|((uint32_t)p[6]<<24);
  if (temperature < -20 || temperature > 60 || p[7]>100 ||
      raw==std::string("\xaa\xbb\xcc\xdd\xee\xff\x99\x88\x77\x66\x00\x00\x00\x00\x00",15)) {
    Serial.println("INVALID_MEASUREMENT"); return;
  }
  String id=randomId(), hex;
  for (size_t i=0;i<raw.size();++i) { char b[3]; snprintf(b,3,"%02x",p[i]); hex+=b; }
  DynamicJsonDocument doc(1536);
  doc["version"]=1; doc["measurement_id"]=id; doc["device_id"]=deviceId;
  doc["sensor_id"]=SENSOR; doc["source"]="esp32_direct_test";
  doc["boot_id"]=bootId; doc["uptime_seconds"]=esp_timer_get_time()/1000000LL;
  time_t now=time(nullptr);
  if (now>1767225600) {
    struct tm utc; gmtime_r(&now,&utc); char text[24]; strftime(text,24,"%Y-%m-%dT%H:%M:%SZ",&utc);
    doc["measured_at"]=text; doc["time_quality"]="network_unverified";
  } else { doc["measured_at"]=nullptr; doc["time_quality"]="unknown"; }
  doc["temperature_c"]=temperature; doc["moisture_percent"]=p[7];
  doc["illuminance_lux"]=lux; doc["conductivity_us_cm"]=p[8]|(p[9]<<8);
  doc["raw_hex"]=hex;
  String body; serializeJson(doc,body);
  String temp="/"+id+".tmp", path="/"+id+".json";
  File f=LittleFS.open(temp,"w");
  if (!f) { Serial.println("STORAGE_WRITE_ERROR"); return; }
  size_t written=f.print(body); f.flush(); f.close();
  if (written!=body.length() || !LittleFS.rename(temp,path)) {
    Serial.println("STORAGE_WRITE_ERROR"); return;
  }
  Serial.println("MEASUREMENT_STORED");
  ++stored; prefs.putUInt("stored",stored);
}
void sendPending() {
  if (!storageReady || WiFi.status()!=WL_CONNECTED || endpoint.isEmpty() || token.isEmpty() || ca.isEmpty()) return;
  if (time(nullptr)<1767225600) { Serial.println("TLS_WAITING_FOR_CLOCK"); return; }
  File root=LittleFS.open("/");
  unsigned sent=0;
  for (File f=root.openNextFile(); f && sent<8; f=root.openNextFile()) {
    String name=f.name();
    if (!name.endsWith(".json")) { f.close(); continue; }
    if (f.size()>2048) { f.close(); Serial.println("QUEUE_RECORD_INVALID"); break; }
    String body=f.readString(); f.close();
    DynamicJsonDocument record(2048);
    if (deserializeJson(record,body)) { Serial.println("QUEUE_RECORD_INVALID"); break; }
    WiFiClientSecure transport; transport.setCACert(ca.c_str());
    HTTPClient http; http.setTimeout(10000); http.setConnectTimeout(5000);
    if (!http.begin(transport,endpoint)) break;
    http.addHeader("Authorization","Bearer "+token);
    http.addHeader("Content-Type","application/json");
    int code=http.POST(body);
    String reply;
    if (code==200 && http.getSize()>=0 && http.getSize()<=1024) reply=http.getString();
    http.end();
    DynamicJsonDocument ack(1024);
    if (code!=200 || deserializeJson(ack,reply) || ack["stored"]!=true ||
        ack["measurement_id"].as<String>()!=record["measurement_id"].as<String>() ||
        ack["sha256"].as<String>()!=digest(body)) {
      Serial.println("UPLOAD_UNCONFIRMED"); break;
    }
    String path=name.startsWith("/") ? name : "/"+name;
    if (!LittleFS.remove(path)) { Serial.println("ACK_DELETE_FAILED"); break; }
    ++sent; Serial.println("UPLOAD_CONFIRMED");
  }
}
void loadNetwork() {
  DynamicJsonDocument settings(8192);
  if (deserializeJson(settings,prefs.getString("network"))) return;
  ssid=settings["ssid"].as<String>(); password=settings["password"].as<String>();
  endpoint=settings["endpoint"].as<String>(); token=settings["token"].as<String>(); ca=settings["ca"].as<String>();
  if (!ssid.isEmpty()) {
    WiFi.mode(WIFI_STA); WiFi.persistent(false); WiFi.setAutoReconnect(true); WiFi.begin(ssid.c_str(),password.c_str());
    configTime(0,0,"pool.ntp.org","time.cloudflare.com");
  }
}
void command(const String &text) {
  if (text=="status") {
    Serial.printf("build=trial-v2 storage=%d pending=%u wifi=%d collecting=%d free_heap=%u boots=%u attempts=%u stored=%u trial_until=%llu next_at=%llu clock=%lld\n",storageReady,pending(),WiFi.status()==WL_CONNECTED,collecting,ESP.getFreeHeap(),boots,attempts,stored,trialUntil,nextAt,(long long)time(nullptr));
  } else if (text=="identity") { Serial.println(deviceId);
  } else if (text=="format-new-storage") {
    if (storageReady) { Serial.println("REFUSED_STORAGE_ALREADY_MOUNTED"); return; }
    storageReady=LittleFS.format() && LittleFS.begin(false); Serial.println(storageReady ? "STORAGE_READY" : "STORAGE_ERROR");
  } else if (text=="collect") collect();
  else if (text=="start-trial") {
    if (!storageReady || WiFi.status()!=WL_CONNECTED || time(nullptr)<1767225600 || endpoint.isEmpty()) {
      Serial.println("TRIAL_NOT_READY"); return;
    }
    if (collecting) { Serial.println("TRIAL_ALREADY_ACTIVE"); return; }
    trialUntil=(uint64_t)time(nullptr)+3ULL*86400;
    nextAt=0;
    // Expiration et échéance écrites avant l'activation persistante.
    if (prefs.putULong64("trial_until",trialUntil)!=8 || prefs.putULong64("next_at",0)!=8 ||
        prefs.putBool("collecting",true)!=1) { Serial.println("TRIAL_STORAGE_ERROR"); return; }
    collecting=true; nextRead=0; Serial.println("TRIAL_ENABLED_72H");
  }
  else if (text=="start") { Serial.println("USE_START_TRIAL_72H"); }
  else if (text=="stop") {
    collecting=false;
    if (prefs.putBool("collecting",false)!=1) { Serial.println("STOP_NOT_PERSISTED"); return; }
    Serial.println("COLLECTION_DISABLED_PERSISTENT");
  }
  else if (text.startsWith("config ")) {
    DynamicJsonDocument doc(8192);
    if (deserializeJson(doc,text.substring(7)) || !doc["ssid"].is<const char*>() ||
        !doc["password"].is<const char*>() || !doc["endpoint"].is<const char*>() ||
        !doc["token"].is<const char*>() || !doc["ca"].is<const char*>()) { Serial.println("CONFIG_INVALID"); return; }
    String url=doc["endpoint"].as<String>();
    if (!url.startsWith("https://") || doc["token"].as<String>().length()<32 ||
        doc["ssid"].as<String>().length()>32 || doc["password"].as<String>().length()>64 ||
        doc["ca"].as<String>().indexOf("BEGIN CERTIFICATE")<0) { Serial.println("CONFIG_INVALID"); return; }
    // Ne jamais réafficher les paramètres reçus sur le port USB.
    String settings; serializeJson(doc,settings);
    if (prefs.putString("network",settings)!=settings.length()) { Serial.println("CONFIG_STORAGE_ERROR"); return; }
    loadNetwork(); Serial.println("CONFIG_SAVED");
  } else Serial.println("UNKNOWN_COMMAND");
}
void setup() {
  Serial.begin(115200); prefs.begin("gruterra",false);
  deviceId=prefs.getString("device_id");
  if (deviceId.isEmpty()) { deviceId=randomId(); prefs.putString("device_id",deviceId); }
  bootId=randomId(); storageReady=LittleFS.begin(false);
  attempts=prefs.getUInt("attempts",0); stored=prefs.getUInt("stored",0);
  boots=prefs.getUInt("boots",0)+1; prefs.putUInt("boots",boots);
  trialUntil=prefs.getULong64("trial_until",0); nextAt=prefs.getULong64("next_at",0);
  collecting=prefs.getBool("collecting",false) && trialUntil>0;
  NimBLEDevice::init("Gruterra-test"); loadNetwork();
  input.reserve(8192);
  Serial.println("GRUTERRA_TRIAL_V2_READY");
}
void loop() {
  while (Serial.available()) {
    char ch=Serial.read();
    if (ch=='\n') { if (!discardInput) command(input); input=""; discardInput=false; }
    else if (ch!='\r') {
      if (discardInput) continue;
      if (input.length()<8192) input+=ch;
      else { input=""; discardInput=true; Serial.println("COMMAND_TOO_LONG"); }
    }
  }
  uint64_t now=esp_timer_get_time()/1000000LL;
  uint64_t utc=(uint64_t)time(nullptr);
  // Après redémarrage attendre l'heure réseau avant de lire : pas de rafale
  // de rattrapage et pas de prolongation silencieuse de l'essai.
  if (collecting && utc>1767225600) {
    if (utc>=trialUntil) {
      collecting=false; prefs.putBool("collecting",false);
      Serial.println("TRIAL_FINISHED");
    } else if (utc>=nextAt && now>=nextRead) {
      nextAt=utc+INTERVAL;
      // Réserver l'échéance avant la lecture pour éviter une double lecture au reboot.
      if (prefs.putULong64("next_at",nextAt)==8) collect();
      else Serial.println("SCHEDULE_STORAGE_ERROR");
      nextRead=now+INTERVAL;
    }
  }
  if (now>=nextSend) { sendPending(); nextSend=now+60; }
  delay(10);
}
