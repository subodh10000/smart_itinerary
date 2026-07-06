// POST + parse the backend's SSE stream (EventSource can't POST, so we read
// the response body manually and split on blank lines).
export async function planItinerary(body, onStatus) {
  const res = await fetch("/api/itinerary", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok || !res.body) throw new Error(`Backend error (${res.status})`);

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let itinerary = null;
  let streamError = null;

  const processChunk = (chunk) => {
    const line = chunk.split("\n").find((l) => l.startsWith("data: "));
    if (!line) return;
    const event = JSON.parse(line.slice(6));
    if (event.type === "status") onStatus(event.message);
    else if (event.type === "itinerary") itinerary = event.data;
    else if (event.type === "error") streamError = event.message;
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      // Flush any final SSE frame that may not be followed by another chunk.
      if (buffer.trim()) processChunk(buffer.trim());
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop();
    for (const chunk of chunks) processChunk(chunk);
    if (streamError) throw new Error(streamError);
  }
  if (streamError) throw new Error(streamError);
  if (!itinerary) throw new Error("Stream ended without an itinerary.");
  return itinerary;
}
