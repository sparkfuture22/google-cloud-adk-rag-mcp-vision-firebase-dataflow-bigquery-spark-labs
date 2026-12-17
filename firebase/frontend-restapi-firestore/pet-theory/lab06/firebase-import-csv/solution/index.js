const {parse} = require('csv-parse/sync');
const {readFile} = require('fs').promises;
const {Firestore} = require('@google-cloud/firestore');
const {Logging} = require('@google-cloud/logging');

const db = new Firestore();

function writeToFirestore(records) {
  const batchCommits = [];
  let batch = db.batch();
  records.forEach((record, i) => {
    const docRef = db.collection('data').doc(record.show_id);
    batch.set(docRef, record);
    if ((i + 1) % 500 === 0) {
      console.log(`Writing record ${i + 1}`);
      batchCommits.push(batch.commit());
      batch = db.batch();
    }
  });
  batchCommits.push(batch.commit());
  return Promise.all(batchCommits);
}

async function writeOptionalAuditLog(recordCount) {
  try {
    const logging = new Logging();
    const project =
      process.env.GOOGLE_CLOUD_PROJECT ||
      process.env.DEVSHELL_PROJECT_ID ||
      (await logging.auth.getProjectId());
    if (!project) {
      return;
    }
    const logName = `projects/${project}/logs/qwiklabs-logging`;
    const log = logging.log(logName);
    const metadata = {
      resource: {type: 'global'},
      logName,
      severity: 'INFO',
    };
    const entry = log.entry(metadata, 'firestore_db');
    await log.write([entry]);
  } catch (err) {
    console.warn(`Optional Cloud Logging skipped (${err.message || err}); wrote ${recordCount} records to Firestore.`);
  }
}

async function importCsv(csvFileName) {
  const fileContents = (await readFile(csvFileName, 'utf8')).replace(/\r\n/g, '\n');
  const records = parse(fileContents, {columns: true});
  await writeToFirestore(records);
  console.log(`Wrote ${records.length} records`);
  await writeOptionalAuditLog(records.length);
  console.log('Firestore import completed.');
}

if (process.argv.length < 3) {
  console.error('Please include a path to a csv file');
  process.exit(1);
}

importCsv(process.argv[2]).catch((e) => {
  console.error(e);
  process.exit(1);
});
