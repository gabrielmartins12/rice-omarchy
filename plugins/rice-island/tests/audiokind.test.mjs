import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"

const src = readFileSync(new URL("../AudioKind.js", import.meta.url), "utf8").replace(".pragma library", "")
const A = new Function(src + "; return { kind, screenFor, btAddress }")()

// Invented nodes shaped like pw-dump's (only the properties that matter).
const USB = { "device.api": "alsa", "device.bus": "usb", "device.icon-name": "audio-card-analog", "device.profile.name": "analog-stereo",
  "api.alsa.path": "front:2", "node.name": "alsa_output.usb-Acme_USB_Audio_0000000000-01.analog-stereo", "node.nick": "Acme USB Audio" }
const SPDIF = { "device.api": "alsa", "device.bus": "pci", "device.icon-name": "audio-card-analog", "device.profile.name": "iec958-stereo",
  "api.alsa.path": "iec958:1", "node.name": "alsa_output.pci-0000_01_00.4.iec958-stereo", "node.nick": "ACME100 Digital", "alsa.name": "ACME100 Digital" }
const MONITOR = { "device.api": "alsa", "device.bus": "pci", "device.icon-name": "audio-card-analog", "device.profile.name": "hdmi-stereo-extra1",
  "api.alsa.path": "hdmi:0,1", "node.name": "alsa_output.pci-0000_02_00.1.hdmi-stereo-extra1", "node.nick": "ACME27", "alsa.name": "ACME27",
  "node.description": "Acme GPU High Definition Audio Controller Digital Stereo (HDMI 2) [ACME27]" }
// A Bluetooth headset as WirePlumber names it.
const BT = { "device.api": "bluez5", "api.bluez5.address": "02:00:00:11:22:33", "api.bluez5.profile": "a2dp-sink", "device.form-factor": "headphone",
  "device.icon-name": "audio-headphones-bluetooth", "node.name": "bluez_output.02_00_00_11_22_33.1", "node.description": "Acme Headphones" }
const SCREENS = [{ name: "HDMI-A-1", model: "ACME FULL HD" }, { name: "DP-1", model: "ACME27" }]

test("headphones, headsets and Bluetooth audio get the headphones icon", () => {
  assert.equal(A.kind(BT, BT["node.name"]), "head")
  assert.equal(A.kind({ "device.form-factor": "headset", "device.bus": "usb" }, "alsa_output.usb-x"), "head")
  assert.equal(A.kind({}, "bluez_output.00_11_22_33_44_55.1"), "head")
})

test("HDMI and DisplayPort outputs are the monitor's speakers", () => {
  assert.equal(A.kind(MONITOR, MONITOR["node.name"]), "speaker")
  assert.equal(A.kind({ "device.profile.name": "hdmi-stereo" }, "alsa_output.pci-0000_03_00.0.hdmi-stereo"), "speaker")
})

test("a sound card or a USB device without a form factor is a plain output", () => {
  assert.equal(A.kind(USB, USB["node.name"]), "vol")
  assert.equal(A.kind(SPDIF, SPDIF["node.name"]), "vol")
  assert.equal(A.kind(null, ""), "vol")
})

test("a monitor output names its screen connector when the model matches", () => {
  assert.equal(A.screenFor(MONITOR, SCREENS), "DP-1")
  assert.equal(A.screenFor(SPDIF, SCREENS), "")
  assert.equal(A.screenFor(MONITOR, []), "")
  assert.equal(A.screenFor({}, SCREENS), "")
})

test("a Bluetooth output gives its device address, from the property or the node name", () => {
  assert.equal(A.btAddress(BT, BT["node.name"]), "02:00:00:11:22:33")
  assert.equal(A.btAddress({}, "bluez_output.02_00_00_11_22_33.1"), "02:00:00:11:22:33")
  assert.equal(A.btAddress(USB, USB["node.name"]), "")
})
