/*
 * FileTransfer - WiFi access point and captive portal for downloading captures
 *
 * Brings up a WPA2 SoftAP, hijacks DNS so every hostname resolves to the
 * device, and serves a page listing the BMP files on the SD card with inline
 * previews and download links.
 *
 * The AP password is generated once and kept in NVS, so a phone that has joined
 * before rejoins without another scan.
 *
 * Call transferLoop() from the main loop while transfer mode is active; the web
 * server is synchronous and only advances when polled.
 */

#ifndef FILE_TRANSFER_H
#define FILE_TRANSFER_H

#include <Arduino.h>

// Address the portal is reachable at. Fixed so it can be printed on screen.
#define TRANSFER_PORTAL_IP "192.168.4.1"

// Start the access point, DNS responder and web server.
// Returns false if the access point could not be started.
bool transferBegin();

// Service one DNS request and one HTTP client. Call every loop() iteration.
void transferLoop();

// Stop both servers and power the radio down.
void transferEnd();

const char* transferSSID();
const char* transferPassword();

// Payload for the QR code that joins the network.
String transferJoinQR();

// Number of stations currently associated.
int transferClientCount();

// Count of downloadable images, from a single scan of the SD card root.
int transferImageCount();

#endif // FILE_TRANSFER_H
