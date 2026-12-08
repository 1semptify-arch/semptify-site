const ORIGIN = "https://semptify-jsam.onrender.com";
const APEX = "https://semptify.org";

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.hostname === "www.semptify.org") {
      url.hostname = "semptify.org";
      return Response.redirect(url.toString(), 301);
    }
    const isRead = request.method === "GET" || request.method === "HEAD";
    if (isRead) {
      const res = await env.ASSETS.fetch(request);
      if (res.status !== 404) return res;
    }
    return fetch(ORIGIN + url.pathname + url.search, {
      method: request.method,
      headers: request.headers,
      body: isRead ? undefined : request.body,
      redirect: "manual",
    });
  },
};
