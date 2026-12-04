const { app, semantic } = require('./src/app');
const port = Number(process.env.PORT || 3000);
if (require.main === module) {
  semantic('/health').then(() => {
    const server = app.listen(port, () => console.log(`Sonora disponible en http://localhost:${port}`));
    for (const signal of ['SIGTERM', 'SIGINT', 'SIGBREAK']) {
      process.on(signal, () => server.close(() => process.exit(0)));
    }
  }).catch((error) => { console.error(error.message); process.exit(1); });
}
module.exports = { app };
