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
    // Clean up surrounding white space
    const cleaned = chunk.trim();
    if (!cleaned || !cleaned.startsWith("data: ")) return;

    try {
      // Strip out the "data: " prefix and parse the ENTIRE rest of the block string
      const jsonStr = cleaned.slice(6).trim();
      const event = JSON.parse(jsonStr);

      if (event.type === "status") {
        onStatus(event.message);
      } else if (event.type === "itinerary") {
        itinerary = event.data;
      } else if (event.type === "error") {
        streamError = event.message;
      }
    } catch (err) {
      console.error("Failed parsing SSE event block. Length:", cleaned.length, err);
    }
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      // Flush any final SSE frame that may not be followed by another chunk.
      if (buffer.trim()) processChunk(buffer.trim());
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    
    // Split chunks cleanly on the standard SSE double-newline boundary
    const chunks = buffer.split("\n\n");
    buffer = chunks.pop(); // Retain incomplete line fragments in the buffer
    
    for (const chunk of chunks) {
      processChunk(chunk);
    }
    
    if (streamError) throw new Error(streamError);
  }

  if (streamError) throw new Error(streamError);
  if (!itinerary) throw new Error("Stream ended without an itinerary.");
  return itinerary;
}