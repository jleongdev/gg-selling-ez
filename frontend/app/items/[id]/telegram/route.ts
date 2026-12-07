export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  if (process.env.NODE_ENV !== "development") {
    return new Response(null, { status: 404 });
  }

  const loopback = request.headers.get("host")?.match(/^127\.0\.0\.1(?::([1-9]\d{0,4}))?$/);
  const port = loopback?.[1];
  if (!loopback || (port && Number(port) > 65535)) {
    return new Response(null, { status: 404 });
  }

  const { id } = await params;
  const { protocol } = new URL(request.url);
  const origin = `${protocol}//localhost${port ? `:${port}` : ""}`;
  return Response.redirect(new URL(`/items/${encodeURIComponent(id)}`, origin), 307);
}
