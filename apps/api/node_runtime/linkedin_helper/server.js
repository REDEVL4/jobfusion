const http = require("http");
const linkedin = require("linkedin-jobs-api");

const PORT = process.env.PORT || 3010;

function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    let raw = "";
    req.on("data", (chunk) => {
      raw += chunk;
    });
    req.on("end", () => {
      if (!raw) {
        resolve({});
        return;
      }
      try {
        resolve(JSON.parse(raw));
      } catch (error) {
        reject(error);
      }
    });
    req.on("error", reject);
  });
}

function sendJson(res, status, payload) {
  res.writeHead(status, { "Content-Type": "application/json" });
  res.end(JSON.stringify(payload));
}

function toQueryOptions(payload) {
  return {
    keyword: payload.keyword || "",
    location: payload.location || "",
    dateSincePosted: payload.dateSincePosted || "",
    jobType: payload.jobType || "",
    remoteFilter: payload.remoteFilter || "",
    salary: payload.salary || "",
    experienceLevel: payload.experienceLevel || "",
    limit: String(payload.limit || "10"),
    page: String(payload.page || "0"),
    sortBy: payload.sortBy || "recent",
    has_verification: Boolean(payload.has_verification || false),
    under_10_applicants: Boolean(payload.under_10_applicants || false),
  };
}

const server = http.createServer(async (req, res) => {
  if (req.method === "GET" && req.url === "/health") {
    sendJson(res, 200, { status: "ok" });
    return;
  }

  if (req.method === "POST" && req.url === "/query") {
    try {
      const payload = await readJsonBody(req);
      const queryOptions = toQueryOptions(payload);
      const results = await linkedin.query(queryOptions);
      sendJson(res, 200, { items: Array.isArray(results) ? results : [] });
      return;
    } catch (error) {
      sendJson(res, 502, { detail: error instanceof Error ? error.message : "LinkedIn helper failed" });
      return;
    }
  }

  sendJson(res, 404, { detail: "Not found" });
});

server.listen(PORT, "0.0.0.0");
