import { parseArgs } from 'node:util';
import { publishReply } from './producer-reply.js';

const { values, positionals } = parseArgs({ allowPositionals: true, options: {
  'response-id': { type: 'string' }, 'request-id': { type: 'string' }, url: { type: 'string' },
} });
const reportId = positionals[0];
if (!reportId || positionals.length !== 1) throw new Error('Supply one report ID.');
await publishReply(reportId, {
  ...(values['response-id'] ? { responseId: values['response-id'] } : {}),
  ...(values['request-id'] ? { requestId: values['request-id'] } : {}),
  ...(values.url ? { url: values.url } : {}),
});
