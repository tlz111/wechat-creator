import test from 'node:test'
import assert from 'node:assert/strict'
import { apply, inject } from '../index.js'

test('wechat-creator registers a loadable skill', async () => {
  let factory
  const ctx = {
    skills: {
      registerProvider(create) {
        factory = create
        return () => {}
      },
    },
  }

  apply(ctx)
  assert.deepEqual(inject, ['skills'])
  assert.equal(typeof factory, 'function')

  const provider = factory({ invalidate() {} })
  const observation = await provider.list()
  assert.equal(observation.complete, true)
  assert.equal(observation.candidates.length, 1)

  const candidate = observation.candidates[0]
  assert.equal(candidate.name, 'wechat-creator')
  assert.equal(candidate.provider, 'wechat-creator')
  assert.equal(candidate.invocation.modelInvocable, true)
  assert.equal(candidate.invocation.userInvocable, true)
  assert.equal(candidate.resourceBase.kind, 'directory')
  assert.ok(candidate.description.length > 40)

  const definition = await provider.get(candidate)
  assert.equal(definition.name, 'wechat-creator')
  assert.match(definition.content, /fetch_wechat\.py/)
  assert.match(definition.content, /build_article\.py/)
  assert.match(definition.content, /make_cover\.py/)
  assert.match(definition.content, /证据分层/)
  assert.match(definition.content, /每篇至少一处边界/)
  assert.match(definition.content, /follow-previous/)
  assert.match(definition.content, /dialogue/)
})
