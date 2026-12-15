import {test} from "node:test"
import assert from "node:assert/strict"
import {moveScene,sceneCaptions} from "./app/story.ts"

test("captions keep empty scenes and Myanmar text",()=>{
  assert.deepEqual(sceneCaptions("မင်္ဂလာပါ\r\n\r\nLake\n",3),["မင်္ဂလာပါ","","Lake"])
  assert.deepEqual(sceneCaptions("",2),[])
})
test("reject excess lines and unsafe formatting",()=>{
  for (const text of ["a\nb","{a}","x".repeat(81),"a\\b"]) assert.throws(()=>sceneCaptions(text,1))
})
test("move within bounds without mutating state",()=>{
  const original = ["A","B","C"]
  assert.deepEqual(moveScene(original,1,-1),["B","A","C"])
  assert.deepEqual(moveScene(original,0,-1),["A","B","C"])
  assert.deepEqual(original,["A","B","C"])
})

test("duplicate images retain their own timing and caption",()=>{
  const a={id:"same",seconds:1,caption:"A"}
  const b={id:"same",seconds:7,caption:"B"}
  assert.deepEqual(moveScene([a,b],0,1),[b,a])
})
