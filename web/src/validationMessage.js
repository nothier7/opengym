// FastAPI reports invalid input (422) as [{ loc: [..., field], msg }]. Turn the
// first problem into a sentence, naming the field when the server does.
export function validationMessage(detail, labels = {}, fallback = 'Check the highlighted details.') {
  if (typeof detail === 'string') return detail;
  const first = Array.isArray(detail) ? detail[0] : null;
  if (!first?.msg) return fallback;
  const message = first.msg.replace(/^Value error, /, '');
  const field = labels[first.loc?.at(-1)];
  return field ? `${field}: ${message}` : message;
}
