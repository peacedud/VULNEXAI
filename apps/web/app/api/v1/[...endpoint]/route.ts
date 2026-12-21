import { NextRequest } from "next/server";
async function gateway(req: NextRequest) {
  const u = req.nextUrl;
  if (
    !/^\/api\/v1\/[a-zA-Z0-9_./-]+$/.test(u.pathname) ||
    u.pathname.includes("..")
  )
    return new Response(null, { status: 400 });
  const h = new Headers();
  const token = req.cookies.get("vx_session")?.value;
  if (token && /^[A-Za-z0-9_-]+$/.test(token))
    h.set("cookie", "vx_session=" + token);
  for (const name of ["content-type", "origin", "x-vulnex", "last-event-id"]) {
    const value = req.headers.get(name);
    if (value) h.set(name, value);
  }
  h.set(
    "x-vx-client",
    req.headers.get("x-forwarded-for")?.split(",").at(-1)?.trim() || "gateway",
  );
  if (
    req.method !== "GET" &&
    (!req.headers.has("content-length") ||
      Number(req.headers.get("content-length")) > 18 * 1024 * 1024)
  )
    return Response.json({ detail: "Request is too large." }, { status: 413 });
  try {
    const res = await fetch(
      (process.env.API_URL || "http://127.0.0.1:8100") + u.pathname + u.search,
      {
        headers: h,
        method: req.method,
        body: req.method === "GET" ? undefined : await req.arrayBuffer(),
        redirect: "error",
        cache: "no-store",
        signal: req.signal,
      },
    );
    const headers = new Headers({
      "cache-control": "no-store",
      "X-Accel-Buffering": "no",
    });
    for (const name of ["content-type", "set-cookie", "content-disposition"]) {
      const v = res.headers.get(name);
      if (v) headers.set(name, v);
    }
    return new Response(res.body, { status: res.status, headers });
  } catch {
    return Response.json(
      { detail: "The analysis API is unavailable." },
      { status: 503 },
    );
  }
}
export { gateway as GET, gateway as POST, gateway as DELETE, gateway as PATCH };
