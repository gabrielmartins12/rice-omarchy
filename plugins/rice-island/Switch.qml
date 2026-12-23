import QtQuick
import qs.Ui

// Omarchy's switch, reachable by keyboard: Enter or Space flips it.
ToggleSwitch {
  activeFocusOnTab: true
  hasCursor: activeFocus
  Keys.onReturnPressed: toggled()
  Keys.onEnterPressed: toggled()
  Keys.onSpacePressed: toggled()
}
