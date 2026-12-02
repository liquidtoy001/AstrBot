/** Split file text into lines, each keeping its own line terminator. */
export function workspaceFileLines(content: string): string[] {
  // Include the original terminator with each real line. A final newline does
  // not introduce an extra line into the selection.
  return content.match(/[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$/g) ?? [];
}

function backtickDelimiter(text: string, minimum: number): string {
  let length = minimum;
  for (const run of text.matchAll(/`+/g)) {
    length = Math.max(length, run[0].length + 1);
  }
  return "`".repeat(length);
}

/**
 * Format lines `first`..`last` (1-based, inclusive) of a workspace file as a
 * labelled Markdown code block for the chat draft.
 *
 * @returns The quote, or null for an empty path or a range outside the file.
 */
export function formatWorkspaceFileQuote(
  path: string,
  lines: string[],
  first: number,
  last: number,
): string | null {
  if (
    !path ||
    !Number.isInteger(first) ||
    !Number.isInteger(last) ||
    first < 1 ||
    first > last ||
    last > lines.length
  ) {
    return null;
  }
  const lineRange = first === last ? `L${first}` : `L${first}-L${last}`;
  // Keep a multi-line filename from changing the shape of the Markdown.
  const printablePath = /[\r\n\t]/.test(path) ? JSON.stringify(path) : path;
  const label = `${printablePath}:${lineRange}`;
  const inline = backtickDelimiter(label, 1);
  const padding = /^[` ]/.test(label) ? " " : "";
  const body = lines.slice(first - 1, last).join("");
  const fence = backtickDelimiter(body, 3);
  const newline = /[\r\n]$/.test(body) ? "" : "\n";
  return `${inline}${padding}${label}${padding}${inline}\n${fence}\n${body}${newline}${fence}`;
}
