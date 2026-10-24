#include "FileTransfer.h"

#include <WiFi.h>
#include <WebServer.h>
#include <DNSServer.h>
#include <Preferences.h>
#include <SD.h>
#include <esp_system.h>

static WebServer server(80);
static DNSServer dnsServer;
static Preferences transferPrefs;

static const IPAddress PORTAL_IP(192, 168, 4, 1);
static const IPAddress PORTAL_MASK(255, 255, 255, 0);

static bool _active = false;
static char _ssid[24] = {0};
static char _password[16] = {0};

// ============== Credentials ==============

// Ambiguous glyphs are left out so the password shown on the 8x8 font can be
// typed by hand when a scanner is not available.
static const char PASSWORD_ALPHABET[] =
    "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789";

static void buildSSID() {
    uint64_t mac = ESP.getEfuseMac();
    snprintf(_ssid, sizeof(_ssid), "A3080-CAM-%02X%02X",
             (uint8_t)(mac >> 8), (uint8_t)mac);
}

// The password is generated once and kept, so a phone that has joined before
// reconnects on its own. Deriving it from the MAC instead would make it public:
// the MAC is the BSSID and goes out in every beacon.
static void loadOrCreatePassword() {
    transferPrefs.begin("a3080cam", false);
    String stored = transferPrefs.getString("apPass", "");
    
    if (stored.length() >= 8 && stored.length() < sizeof(_password)) {
        strncpy(_password, stored.c_str(), sizeof(_password) - 1);
    } else {
        const size_t alphabetSize = sizeof(PASSWORD_ALPHABET) - 1;
        for (int i = 0; i < 8; i++) {
            _password[i] = PASSWORD_ALPHABET[esp_random() % alphabetSize];
        }
        _password[8] = '\0';
        transferPrefs.putString("apPass", _password);
        Serial.printf("Transfer: generated new AP password\n");
    }
    
    transferPrefs.end();
}

// ============== File helpers ==============

// An allowlist rather than a blocklist, which settles three problems at once:
// the query string cannot walk out of the card root, and a name can be dropped
// into an HTML attribute and a URL without escaping. Anything on the card that
// does not fit the rule is simply not listed or served.
static bool isSafeName(const String& name) {
    if (name.length() == 0 || name.length() > 64) return false;
    
    for (size_t i = 0; i < name.length(); i++) {
        char c = name[i];
        bool allowed = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')
                    || (c >= '0' && c <= '9')
                    || c == '.' || c == '_' || c == '-';
        if (!allowed) return false;
    }
    if (name.indexOf("..") >= 0) return false;
    
    String lower = name;
    lower.toLowerCase();
    return lower.endsWith(".bmp");
}

static bool isImageEntry(const String& rawName, String& bareName) {
    bareName = rawName;
    while (bareName.startsWith("/")) {
        bareName = bareName.substring(1);
    }
    return isSafeName(bareName);
}

// ============== Page ==============

static const char PAGE_HEAD[] PROGMEM =
    "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
    "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
    "<title>Canon't EOS</title><style>"
    ":root{color-scheme:dark}*{box-sizing:border-box}"
    "body{margin:0;padding:16px;background:#0e1116;color:#e6edf3;"
    "font:15px/1.45 -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif}"
    "h1{margin:0;font-size:20px;letter-spacing:.4px}"
    ".sub{color:#8b949e;font-size:13px;margin:2px 0 14px}"
    ".note{background:#1c2128;border-left:3px solid #d29922;padding:10px 12px;"
    "border-radius:6px;color:#c9d1d9;font-size:13px;margin-bottom:18px}"
    ".note b{color:#f0b72f}"
    ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:14px}"
    ".card{background:#161b22;border:1px solid #30363d;border-radius:8px;"
    "overflow:hidden;display:flex;flex-direction:column}"
    ".card img{width:100%;aspect-ratio:1/1;display:block;background:#000;"
    "image-rendering:pixelated}"
    ".meta{padding:8px 10px;font-size:12px;color:#8b949e;word-break:break-all}"
    ".meta .name{color:#e6edf3;display:block;margin-bottom:2px}"
    "a.dl{margin-top:auto;display:block;text-align:center;padding:9px;"
    "background:#238636;color:#fff;text-decoration:none;font-size:13px;font-weight:600}"
    "a.dl:active{background:#2ea043}"
    ".empty{color:#8b949e;text-align:center;padding:40px 0}"
    "</style></head><body>"
    "<h1>Canon&#39;t EOS 30x30D</h1>";

static const char PAGE_NOTE[] PROGMEM =
    "<div class=\"note\">On iPhone this page may have opened in the Wi-Fi sign-in "
    "sheet, which <b>cannot save files</b>. To download, open "
    "<b>http://" TRANSFER_PORTAL_IP "</b> in Safari.</div>";

static const char PAGE_TAIL[] PROGMEM =
    "</div></body></html>";

static void handleIndex() {
    server.setContentLength(CONTENT_LENGTH_UNKNOWN);
    server.sendHeader("Cache-Control", "no-store");
    server.send(200, "text/html", "");
    server.sendContent_P(PAGE_HEAD);
    
    File root = SD.open("/");
    if (!root) {
        server.sendContent(F("<div class=\"sub\">SD card unavailable</div>"
                             "</body></html>"));
        server.sendContent("");
        return;
    }
    
    // Counted first so the header can state the total, and so the empty case
    // gets a message instead of a bare grid.
    int count = 0;
    uint32_t totalBytes = 0;
    File entry = root.openNextFile();
    while (entry) {
        String bare;
        if (!entry.isDirectory() && isImageEntry(String(entry.name()), bare)) {
            count++;
            totalBytes += entry.size();
        }
        entry = root.openNextFile();
    }
    
    char header[96];
    snprintf(header, sizeof(header),
             "<div class=\"sub\">%d image%s on the card, %u KB total</div>",
             count, count == 1 ? "" : "s", (unsigned)((totalBytes + 1023) / 1024));
    server.sendContent(header);
    server.sendContent_P(PAGE_NOTE);
    
    if (count == 0) {
        server.sendContent(F("<div class=\"empty\">No captures yet.</div>"
                             "</body></html>"));
        server.sendContent("");
        root.close();
        return;
    }
    
    server.sendContent(F("<div class=\"grid\">"));
    
    // One card per image, emitted as it is found so the response size never
    // depends on how full the card is.
    root.rewindDirectory();
    entry = root.openNextFile();
    while (entry) {
        String bare;
        if (!entry.isDirectory() && isImageEntry(String(entry.name()), bare)) {
            String card;
            card.reserve(320);
            card += F("<div class=\"card\"><img loading=\"lazy\" src=\"/img?f=");
            card += bare;
            card += F("\" alt=\"");
            card += bare;
            card += F("\"><div class=\"meta\"><span class=\"name\">");
            card += bare;
            card += F("</span>");
            card += String(entry.size());
            card += F(" bytes</div><a class=\"dl\" download href=\"/dl?f=");
            card += bare;
            card += F("\">Download</a></div>");
            server.sendContent(card);
        }
        entry = root.openNextFile();
    }
    root.close();
    
    server.sendContent_P(PAGE_TAIL);
    server.sendContent("");
}

static void sendImage(bool asAttachment) {
    String name = server.arg("f");
    
    if (!isSafeName(name)) {
        server.send(400, "text/plain", "Bad file name");
        return;
    }
    
    File file = SD.open("/" + name, FILE_READ);
    if (!file) {
        server.send(404, "text/plain", "Not found");
        return;
    }
    
    if (asAttachment) {
        server.sendHeader("Content-Disposition",
                          "attachment; filename=\"" + name + "\"");
    }
    server.streamFile(file, "image/bmp");
    file.close();
}

static void handleImage() {
    sendImage(false);
}

static void handleDownload() {
    sendImage(true);
}

// Every unmatched request gets a redirect, which is what triggers the portal:
// each OS probes a known URL over plain HTTP and expects an exact response
// (Android an empty 204, Apple a body of "Success"). A 302 fails that check and
// the sign-in sheet appears. Never answer a probe with 204 or "Success" or the
// OS marks the network as online and suppresses the portal.
static void handleNotFound() {
    server.sendHeader("Cache-Control", "no-store, must-revalidate");
    server.sendHeader("Location", String("http://") + TRANSFER_PORTAL_IP + "/");
    server.send(302, "text/plain", "");
}

// ============== Lifecycle ==============

bool transferBegin() {
    if (_active) return true;
    
    buildSSID();
    loadOrCreatePassword();
    
    WiFi.persistent(false);
    WiFi.mode(WIFI_AP);
    
    if (!WiFi.softAPConfig(PORTAL_IP, PORTAL_IP, PORTAL_MASK)) {
        Serial.println("Transfer: softAPConfig failed");
    }
    
    // Four stations is plenty for handing photos to a phone, and each one costs
    // heap for its own buffers.
    if (!WiFi.softAP(_ssid, _password, 1, 0, 4)) {
        Serial.println("Transfer: softAP failed to start");
        WiFi.mode(WIFI_OFF);
        return false;
    }
    
    delay(100); // The AP interface needs a moment before it will answer.
    
    dnsServer.setErrorReplyCode(DNSReplyCode::NoError);
    dnsServer.setTTL(0);
    if (!dnsServer.start(53, "*", PORTAL_IP)) {
        Serial.println("Transfer: DNS server failed to start");
    }
    
    // Routes are registered once for the life of the process. WebServer appends
    // to its handler list and never prunes it, so re-registering on every
    // session would grow the list each time transfer mode is opened.
    static bool routesRegistered = false;
    if (!routesRegistered) {
        server.on("/", HTTP_GET, handleIndex);
        server.on("/img", HTTP_GET, handleImage);
        server.on("/dl", HTTP_GET, handleDownload);
        server.onNotFound(handleNotFound);
        routesRegistered = true;
    }
    server.begin();
    
    _active = true;
    Serial.printf("Transfer: AP \"%s\" up, portal at http://%s\n",
                  _ssid, TRANSFER_PORTAL_IP);
    return true;
}

void transferLoop() {
    if (!_active) return;
    dnsServer.processNextRequest();
    server.handleClient();
}

void transferEnd() {
    if (!_active) return;
    
    server.stop();
    dnsServer.stop();
    WiFi.softAPdisconnect(true);
    WiFi.mode(WIFI_OFF);
    
    _active = false;
    Serial.println("Transfer: AP stopped");
}

const char* transferSSID() {
    if (_ssid[0] == '\0') buildSSID();
    return _ssid;
}

const char* transferPassword() {
    if (_password[0] == '\0') loadOrCreatePassword();
    return _password;
}

String transferJoinQR() {
    // Standard join payload understood by the stock camera app on both phones.
    return String("WIFI:T:WPA;S:") + transferSSID() + ";P:" + transferPassword() + ";;";
}

int transferClientCount() {
    return _active ? WiFi.softAPgetStationNum() : 0;
}

int transferImageCount() {
    File root = SD.open("/");
    if (!root) return 0;
    
    int count = 0;
    File entry = root.openNextFile();
    while (entry) {
        String bare;
        if (!entry.isDirectory() && isImageEntry(String(entry.name()), bare)) {
            count++;
        }
        entry = root.openNextFile();
    }
    root.close();
    return count;
}
