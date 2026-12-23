.pragma library
// How strong the ink (foreground) is for each job, shared by every page and card:
// one hover, one divider, one disabled look. Use as Commons.Util.alpha(ink, T.hover).
var secondary = 0.78  // text that explains (opacity)
var disabled = 0.4    // a control that cannot be used now (opacity)
var divider = 0.09    // hairline between the rows of a group
var hairline = 0.14   // outline of a group or tile
var track = 0.16      // slider and progress track
var surface = 0.07    // quiet filled area: command box, placeholder, chip
var hover = 0.06      // under the pointer
var current = 0.12    // the chosen row, tab or toggle that is on
