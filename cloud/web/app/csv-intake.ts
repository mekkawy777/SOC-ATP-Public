export const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;
const MAX_UPLOAD_RECORDS = 20_000;
const MAX_REQUEST_BYTES = 1024 * 1024;
const MAX_REQUEST_RECORDS = 500;

function csvRecords(csv: string): string[] {
  const records: string[] = [];
  let start = 0;
  let quoted = false;
  let fieldStart = true;
  for (let index = 0; index < csv.length; index++) {
    const char = csv[index];
    if (quoted) {
      if (char === '"' && csv[index + 1] === '"') index++;
      else if (char === '"') quoted = false;
      continue;
    }
    if (char === '"' && fieldStart) {
      quoted = true;
      fieldStart = false;
    } else if (char === "\n" || char === "\r") {
      records.push(csv.slice(start, index));
      if (char === "\r" && csv[index + 1] === "\n") index++;
      start = index + 1;
      fieldStart = true;
    } else {
      fieldStart = char === ",";
    }
  }
  if (quoted) throw new Error("A CSV field has an unclosed quote.");
  records.push(csv.slice(start));
  return records.filter(record => record.trim().length > 0);
}

export function intakeBatches(csv: string): { body: string; count: number }[] {
  const [header, ...records] = csvRecords(csv.replace(/^\uFEFF/, ""));
  if (!header || !records.length) throw new Error("The CSV needs a header and at least one incident.");
  if (records.length > MAX_UPLOAD_RECORDS) throw new Error("Upload at most 20,000 incidents per CSV.");

  const encoder = new TextEncoder();
  const headerBytes = encoder.encode(header).length + 1;
  const batches: { body: string; count: number }[] = [];
  let pending: string[] = [];
  let size = headerBytes;

  function flush() {
    batches.push({ body: [header, ...pending].join("\n"), count: pending.length });
    pending = [];
    size = headerBytes;
  }

  for (const record of records) {
    const bytes = encoder.encode(record).length + 1;
    if (headerBytes + bytes > MAX_REQUEST_BYTES) throw new Error("A CSV record exceeds the 1 MiB request limit.");
    if (pending.length === MAX_REQUEST_RECORDS || size + bytes > MAX_REQUEST_BYTES) flush();
    pending.push(record);
    size += bytes;
  }
  flush();
  return batches;
}
