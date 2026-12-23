# Product

<!-- impeccable:product-schema 1 -->

## Platform

linux-desktop (Omarchy 4.6 on Arch: Hyprland 0.56 compositor, Omarchy shell in Quickshell/QML). Not web; no browser render.

## Users

The user: a developer who programs all day in terminals, editors and AI coding agents (Claude Code, Codex, OpenCode, Antigravity), with communication apps open and music or video playing in the background, possibly on more than one monitor, some of them rotated to portrait.

## Product Purpose

A personal desktop ("rice") that looks like one coherent system and is easier to drive with the mouse: click-to-configure controls (including screen rotation), a dynamic island in the bar center, a few desktop widgets, macOS-like motion. Success: it looks intentional and calm, and long coding sessions stay comfortable.

## Positioning

An agent-aware desktop: the island shows what any coding agent (Claude Code, Antigravity, Codex, OpenCode first) is doing, notifies when it finishes or needs permission, and lets the user approve or deny from the island. Agent-agnostic through one event format and one adapter per agent.

## Operating Context

Long programming sessions. Floating and tiling workspaces both happen (the Omarchy dock only shows on floating ones). Omarchy updates must keep working: customizations live in `~/.config/`, new shell plugins in `~/.config/omarchy/plugins/`, never in `/usr/share/omarchy/`.

## Capabilities and Constraints

- Bar: Omarchy bar stays (workspaces, tray, status icons); the island replaces the center clock.
- Island: a pill with the clock, media and bot faces; a click opens a 900 × 600 panel with a rail and one full settings page per function (Now, Bots, Agents, Media, Wi-Fi, Bluetooth, Sound, Display, Power, Notifications, Weather and time, LocalSend, System). The Agents page is only the usage of the LLMs connected to the bots. Agent permission asks show Allow/Deny only (no "always allow").
- Desktop widgets: calendar, weather, to-do list. Notepad deferred.
- Dock: Omarchy's own; do not fork it.
- No genie minimize effect (Hyprland cannot do it).
- Performance budget: blur and animation must not make the machine feel heavy.

## Brand Commitments

- References: smways "Make Omarchy Look Like This" (glass dock, blurred readable windows, widget cards) and saneAspect's black dynamic island.

## Product Principles

1. Text stays easy to read after hours of code; legibility beats effect.
2. Calm over flashy: color and motion only where they carry information.
3. One system: bar, island, dock, widgets and windows share one palette and one material.
4. Light on the GPU.
5. Survives Omarchy updates.

## Accessibility & Inclusion

Comfortable contrast for long sessions; motion respects `omarchy toggle animations`.
