import { test } from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { fileURLToPath } from "node:url"

const src = readFileSync(fileURLToPath(new URL("../Model.js", import.meta.url)), "utf8").replace(".pragma library", "")
const Model = new Function(src + "\nreturn { loadTodos, addTodo, toggleTodo, removeTodo, saveTodos, monthGrid, weatherRefreshMs }")()

test("add, check and delete tasks", () => {
  let items = Model.addTodo([], "  comprar café  ", "a")
  items = Model.addTodo(items, "revisar PR", "b")
  items = Model.addTodo(items, "   ", "c")
  assert.deepEqual(items.map(i => [i.id, i.text, i.done]), [["a", "comprar café", false], ["b", "revisar PR", false]])
  items = Model.toggleTodo(items, "a")
  assert.equal(items[0].done, true)
  items = Model.toggleTodo(items, "a")
  assert.equal(items[0].done, false)
  items = Model.removeTodo(items, "a")
  assert.deepEqual(items.map(i => i.id), ["b"])
})

test("tasks survive a save and a load", () => {
  const items = Model.toggleTodo(Model.addTodo([], "x", "1"), "1")
  assert.deepEqual(Model.loadTodos(Model.saveTodos(items)), { items, backup: null })
})

test("a missing file starts empty", () => {
  assert.deepEqual(Model.loadTodos(null), { items: [], backup: null })
  assert.deepEqual(Model.loadTodos(""), { items: [], backup: null })
})

test("a corrupt file starts empty and its text goes to todo.json.bad", () => {
  assert.deepEqual(Model.loadTodos("{oops"), { items: [], backup: "{oops" })
  assert.deepEqual(Model.loadTodos('{"items": 3}'), { items: [], backup: '{"items": 3}' })
  const odd = Model.loadTodos('{"v":1,"items":[{"id":"a","text":"ok","done":true},{"id":"b"},7]}')
  assert.deepEqual(odd.items, [{ id: "a", text: "ok", done: true }], "bad rows are dropped, good ones kept")
})

test("the month grid is 6 weeks from the locale's first weekday, today marked", () => {
  // December 2026 starts on a Tuesday.
  const sunday = Model.monthGrid(2026, 11, 0, new Date(2026, 11, 19))
  assert.equal(sunday.length, 42)
  assert.deepEqual(sunday.slice(0, 3).map(c => [c.day, c.inMonth]), [[29, false], [30, false], [1, true]])
  assert.deepEqual(sunday.filter(c => c.today).map(c => c.day), [19])
  const monday = Model.monthGrid(2026, 11, 1, new Date(2025, 0, 1))
  assert.deepEqual(monday.slice(0, 2).map(c => [c.day, c.inMonth]), [[30, false], [1, true]])
  assert.equal(monday.filter(c => c.today).length, 0)
})

test("with no location yet (network down at login) the weather retries every minute", () => {
  assert.equal(Model.weatherRefreshMs(false), 60 * 1000)
  assert.equal(Model.weatherRefreshMs(true), 30 * 60 * 1000)
})
