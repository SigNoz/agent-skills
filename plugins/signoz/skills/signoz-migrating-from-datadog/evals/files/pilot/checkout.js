const StatsD = require('hot-shots')
const stats = new StatsD({ path: process.env.DD_DOGSTATSD_SOCKET })

async function checkout(reserve, region) {
  const started = Date.now()
  try {
    return await reserve()
  } finally {
    stats.distribution('shop.reserve.duration', Date.now() - started, { region })
  }
}

module.exports = checkout
