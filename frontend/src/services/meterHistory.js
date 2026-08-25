export const TRANSFORMER_HISTORY_HOURS = 336


function finiteConsumption(value, index) {
  const number = Number(value)
  if (!Number.isFinite(number) || number < 0) {
    throw new Error(`Reading ${index + 1} must be a non-negative kWh value`)
  }
  return number
}


function timestampFor(value, index) {
  const timestamp = new Date(value)
  if (Number.isNaN(timestamp.getTime())) {
    throw new Error(`Reading ${index + 1} has an invalid timestamp`)
  }
  if (
    timestamp.getUTCMinutes() !== 0
    || timestamp.getUTCSeconds() !== 0
    || timestamp.getUTCMilliseconds() !== 0
  ) {
    throw new Error(`Reading ${index + 1} timestamp must align to the hour`)
  }
  return timestamp
}


function parseDelimited(text) {
  const lines = text.split(/\r?\n/).map(line => line.trim()).filter(Boolean)
  if (!lines.length) throw new Error('Paste readings or choose a CSV/JSON file')

  const firstCells = lines[0].split(',').map(cell => cell.trim())
  const header = firstCells.map(cell => cell.toLowerCase())
  const timestampIndex = header.indexOf('timestamp')
  const consumptionIndex = header.findIndex(name => [
    'electricity_consumption_kwh', 'consumption_kwh', 'kwh', 'value',
  ].includes(name))
  const hasHeader = timestampIndex >= 0 || consumptionIndex >= 0
  const rows = hasHeader ? lines.slice(1) : lines

  return rows.map(line => {
    const cells = line.split(',').map(cell => cell.trim())
    if (hasHeader) {
      const valueIndex = consumptionIndex >= 0 ? consumptionIndex : 0
      return {
        timestamp: timestampIndex >= 0 ? cells[timestampIndex] : null,
        electricity_consumption_kwh: cells[valueIndex],
      }
    }
    if (cells.length === 1) {
      return { timestamp: null, electricity_consumption_kwh: cells[0] }
    }
    return { timestamp: cells[0], electricity_consumption_kwh: cells[1] }
  })
}


function parseRawRows(text) {
  const trimmed = text.trim()
  if (!trimmed) throw new Error('Paste readings or choose a CSV/JSON file')
  if (!trimmed.startsWith('{') && !trimmed.startsWith('[')) {
    return { rows: parseDelimited(trimmed), siteTimezone: null }
  }

  let parsed
  try {
    parsed = JSON.parse(trimmed)
  } catch {
    throw new Error('The JSON input is not valid')
  }
  const rows = Array.isArray(parsed) ? parsed : parsed.readings
  if (!Array.isArray(rows)) {
    throw new Error('JSON must be an array or an object containing a readings array')
  }
  return {
    rows: rows.map(row => (
      typeof row === 'number'
        ? { timestamp: null, electricity_consumption_kwh: row }
        : {
            timestamp: row.timestamp ?? null,
            electricity_consumption_kwh:
              row.electricity_consumption_kwh ?? row.kwh ?? row.value,
          }
    )),
    siteTimezone: Array.isArray(parsed) ? null : parsed.site_timezone ?? null,
  }
}


export function parseTransformerHistory(text, targetTimestamp) {
  const { rows, siteTimezone } = parseRawRows(text)
  if (rows.length !== TRANSFORMER_HISTORY_HOURS) {
    throw new Error(
      `Transformer history requires exactly ${TRANSFORMER_HISTORY_HOURS} readings; received ${rows.length}`,
    )
  }

  const target = timestampFor(targetTimestamp, TRANSFORMER_HISTORY_HOURS)
  const timestampCount = rows.filter(row => row.timestamp).length
  if (timestampCount !== 0 && timestampCount !== rows.length) {
    throw new Error('Either every reading must include a timestamp or none of them should')
  }

  const readings = rows.map((row, index) => {
    const timestamp = row.timestamp
      ? timestampFor(row.timestamp, index)
      : new Date(target.getTime() - (rows.length - index) * 60 * 60 * 1000)
    return {
      timestamp: timestamp.toISOString(),
      electricity_consumption_kwh: finiteConsumption(
        row.electricity_consumption_kwh,
        index,
      ),
    }
  })

  for (let index = 1; index < readings.length; index += 1) {
    const previous = new Date(readings[index - 1].timestamp)
    const current = new Date(readings[index].timestamp)
    if (current.getTime() - previous.getTime() !== 60 * 60 * 1000) {
      throw new Error(`Readings ${index} and ${index + 1} are not one hour apart`)
    }
  }
  const expectedLast = target.getTime() - 60 * 60 * 1000
  if (new Date(readings.at(-1).timestamp).getTime() !== expectedLast) {
    throw new Error('History must end exactly one hour before the forecast target')
  }

  return { readings, siteTimezone }
}


function localHourAndWeekday(timestamp, siteTimezone) {
  let parts
  try {
    parts = new Intl.DateTimeFormat('en-US', {
      timeZone: siteTimezone,
      hour: 'numeric',
      hour12: false,
      weekday: 'short',
    }).formatToParts(timestamp)
  } catch {
    throw new Error('Enter a valid IANA timezone, such as Europe/London')
  }
  const values = Object.fromEntries(
    parts.filter(part => part.type !== 'literal').map(part => [part.type, part.value]),
  )
  return { hour: Number(values.hour) % 24, weekday: values.weekday }
}


export function generateDemoTransformerValues({
  targetTimestamp,
  siteTimezone,
  lag1,
  lag24,
  lag168,
}) {
  const target = timestampFor(targetTimestamp, TRANSFORMER_HISTORY_HOURS)
  const supplied = [lag1, lag24, lag168].map(Number).filter(value => value > 0)
  const typical = supplied.length
    ? supplied.reduce((sum, value) => sum + value, 0) / supplied.length
    : 100

  return Array.from({ length: TRANSFORMER_HISTORY_HOURS }, (_, index) => {
    const back = TRANSFORMER_HISTORY_HOURS - index
    const timestamp = new Date(target.getTime() - back * 60 * 60 * 1000)
    const { hour, weekday } = localHourAndWeekday(timestamp, siteTimezone)
    const weekend = weekday === 'Sat' || weekday === 'Sun'
    const loadFactor = weekend
      ? 0.82
      : 8 <= hour && hour <= 18
        ? 1.16
        : 6 <= hour && hour <= 21
          ? 0.96
          : 0.80
    const variation = 0.025 * Math.sin(back * 0.37)
    return Number((typical * Math.max(0.20, loadFactor + variation)).toFixed(2))
  })
}
