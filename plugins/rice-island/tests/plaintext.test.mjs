// Agent text is untrusted: a summary like "<img src=x>" must show literally.
// Every Text in the island's QML has to be PlainText, the card included.
import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync, readdirSync, existsSync } from "node:fs"
import { join, dirname } from "node:path"
import { fileURLToPath } from "node:url"

const dir = join(dirname(fileURLToPath(import.meta.url)), "..")

function textBlocks(source) {
  const blocks = []
  const re = /(^|[^\w.])Text\s*\{/g
  let m
  while ((m = re.exec(source))) {
    let depth = 0, i = source.indexOf("{", m.index)
    const start = i
    for (; i < source.length; i++) {
      if (source[i] === "{") depth++
      else if (source[i] === "}" && --depth === 0) break
    }
    blocks.push(source.slice(start, i + 1))
  }
  return blocks
}

test("the permission card exists", () => {
  assert.ok(existsSync(join(dir, "PermissionCard.qml")))
})

test("the card wraps the tool's name: cut, it could lose the action", () => {
  const block = textBlocks(readFileSync(join(dir, "PermissionCard.qml"), "utf8")).find(b => /text: card\.request\.tool/.test(b))
  assert.match(block, /wrapMode:\s*Text\.Wrap\b/)
  assert.doesNotMatch(block, /elide|maximumLineCount/)
})

test("every Text in the island renders plain text", () => {
  for (const file of readdirSync(dir).filter(f => f.endsWith(".qml"))) {
    for (const block of textBlocks(readFileSync(join(dir, file), "utf8"))) {
      assert.match(block, /textFormat:\s*Text\.PlainText/, `${file}: a Text without PlainText`)
    }
  }
})

test("the checker itself spots a Text without PlainText", () => {
  assert.equal(textBlocks('Item { Text { text: "a" } Text { textFormat: Text.PlainText } }').length, 2)
  assert.doesNotMatch(textBlocks('Text { text: "<b>" }')[0], /PlainText/)
})

test("bot text with markup stays text", () => {
  const src = readFileSync(join(dir, "Model.js"), "utf8").replace(".pragma library", "")
  const Model = new Function(src + "; return { sanitize, reduceBots, botBubble }")()
  const e = Model.sanitize(JSON.stringify({ event: "bot_say", bot: "claudio", text: "<img src=x onerror=alert(1)>", ts: 1 }))
  const bots = Model.reduceBots({}, e)
  assert.equal(Model.botBubble({ name: "<b>C</b>" }, bots.claudio, "").line, "<img src=x onerror=alert(1)>")
  assert.equal(Model.botBubble({ name: "<b>C</b>" }, bots.claudio, "").title, "<b>C</b> · BOT")
})
