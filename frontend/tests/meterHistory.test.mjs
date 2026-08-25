import test from 'node:test'
import assert from 'node:assert/strict'

import {
  generateDemoTransformerValues,
  parseTransformerHistory,
} from '../src/services/meterHistory.js'


const target = '2026-08-25T14:00:00Z'


test('value-only Transformer input becomes an aligned 336-hour window', () => {
  const text = Array.from({ length: 336 }, (_, index) => String(100 + index)).join('\n')
  const parsed = parseTransformerHistory(text, target)

  assert.equal(parsed.readings.length, 336)
  assert.equal(parsed.readings[0].timestamp, '2026-08-11T14:00:00.000Z')
  assert.equal(parsed.readings.at(-1).timestamp, '2026-08-25T13:00:00.000Z')
  assert.equal(parsed.readings.at(-1).electricity_consumption_kwh, 435)
})


test('timestamped CSV and JSON site timezone are accepted', () => {
  const start = new Date('2026-08-11T14:00:00Z')
  const rows = Array.from({ length: 336 }, (_, index) => ({
    timestamp: new Date(start.getTime() + index * 3600000).toISOString(),
    electricity_consumption_kwh: 50 + index / 10,
  }))
  const parsed = parseTransformerHistory(
    JSON.stringify({ site_timezone: 'Europe/London', readings: rows }),
    target,
  )

  assert.equal(parsed.siteTimezone, 'Europe/London')
  assert.equal(parsed.readings.at(-24).electricity_consumption_kwh, 81.2)
})


test('wrong reading count and misaligned history are rejected', () => {
  assert.throws(
    () => parseTransformerHistory(Array(335).fill('10').join('\n'), target),
    /exactly 336 readings/,
  )

  const start = new Date('2026-08-11T15:00:00Z')
  const csv = ['timestamp,electricity_consumption_kwh']
  for (let index = 0; index < 336; index += 1) {
    csv.push(`${new Date(start.getTime() + index * 3600000).toISOString()},10`)
  }
  assert.throws(
    () => parseTransformerHistory(csv.join('\n'), target),
    /end exactly one hour before/,
  )
})


test('demo generator creates realistic non-negative 336-hour values', () => {
  const values = generateDemoTransformerValues({
    targetTimestamp: target,
    siteTimezone: 'America/Los_Angeles',
    lag1: 659,
    lag24: 700,
    lag168: 680,
  })

  assert.equal(values.length, 336)
  assert.ok(Math.min(...values) > 500)
  assert.ok(Math.max(...values) < 850)
})
