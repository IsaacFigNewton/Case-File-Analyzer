import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { QUEUED_MS, RUNNING_MS } from "../../mock/mockApi.js";
import { setConfig } from "../lib/config.js";
import { fakeApi } from "../test/fakeApi.js";
import { PipelinePage } from "./PipelinePage.jsx";

const POLL_MS = 5;

beforeEach(() => setConfig({ apiEndpoint: "/api" }));
afterEach(() => vi.unstubAllGlobals());

function setup(options) {
  const api = fakeApi(options);
  vi.stubGlobal("fetch", api.fetch);
  render(<PipelinePage pollIntervalMs={POLL_MS} />);
  const panel = (name) => screen.getByRole("region", { name });
  return { api, panel, user: userEvent.setup() };
}

test("Parse starts a run and follows it to success", async () => {
  const { api, panel, user } = setup();
  const parse = panel("Parse");
  expect(await within(parse).findByText("Not run yet")).toBeInTheDocument();
  expect(within(parse).getByText("Raw files in S3")).toBeInTheDocument();

  await user.click(within(parse).getByRole("button", { name: "Parse" }));
  expect(await within(parse).findByText("Queued")).toBeInTheDocument();
  expect(within(parse).getByRole("button", { name: "Running…" })).toBeDisabled();

  api.advance(QUEUED_MS);
  expect(await within(parse).findByText("Running")).toBeInTheDocument();
  expect(within(parse).getByText(/running for/)).toBeInTheDocument();

  api.advance(RUNNING_MS);
  expect(await within(parse).findByText("Succeeded")).toBeInTheDocument();
  expect(within(parse).getByText("Attempted this run")).toBeInTheDocument();
  expect(within(parse).getByText("100%")).toBeInTheDocument();
  expect(within(parse).getByRole("button", { name: "Parse" })).toBeEnabled();
  // the other panel is untouched
  expect(within(panel("Vectorize")).getByText("Not run yet")).toBeInTheDocument();
});

test("a failed run shows its error and the failed case files", async () => {
  const { api, panel, user } = setup({ fail: ["parse"] });
  const parse = panel("Parse");
  await within(parse).findByText("Not run yet");
  await user.click(within(parse).getByRole("button", { name: "Parse" }));
  await within(parse).findByText("Queued");
  api.advance(QUEUED_MS + RUNNING_MS);

  expect(await within(parse).findByText("all 2 attempted case files failed to parse")).toBeInTheDocument();
  expect(parse.querySelector("[data-status]")).toHaveTextContent("Failed"); // "Failed" is also a summary row
  expect(within(parse).getByText("Failed case files (2)")).toBeInTheDocument();
  expect(within(parse).getByText("RuntimeError: ThrottlingException")).toBeInTheDocument();
});

test("a run already in progress is followed on load", async () => {
  const api = fakeApi();
  await api.post("vectorize"); // e.g. started from another tab
  vi.stubGlobal("fetch", api.fetch);
  render(<PipelinePage pollIntervalMs={POLL_MS} />);
  const vectorize = screen.getByRole("region", { name: "Vectorize" });

  expect(await within(vectorize).findByText("Queued")).toBeInTheDocument();
  expect(within(vectorize).getByRole("button", { name: "Running…" })).toBeDisabled();
  api.advance(QUEUED_MS + RUNNING_MS);
  expect(await within(vectorize).findByText("Succeeded")).toBeInTheDocument();
  expect(within(vectorize).getByText("Case files vectorized")).toBeInTheDocument();
});

test("clicking while a run is going (409) attaches to it", async () => {
  const { api, panel, user } = setup();
  const parse = panel("Parse");
  await within(parse).findByText("Not run yet");
  await api.post("parse"); // another tab starts one after this page loaded
  await user.click(within(parse).getByRole("button", { name: "Parse" }));
  expect(await within(parse).findByText("Queued")).toBeInTheDocument();
  const posts = api.fetch.mock.calls.filter(([, init]) => init?.method === "POST");
  expect(posts).toHaveLength(2);
});

test("without config.json both buttons are disabled and nothing is fetched", () => {
  setConfig(null);
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  render(<PipelinePage pollIntervalMs={POLL_MS} />);
  expect(screen.getByRole("alert")).toHaveTextContent("config.json is missing");
  expect(screen.getByRole("button", { name: "Parse" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Vectorize" })).toBeDisabled();
  expect(fetch).not.toHaveBeenCalled();
});

test("a network failure on load is reported", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("Failed to fetch"); }));
  render(<PipelinePage pollIntervalMs={POLL_MS} />);
  const parse = screen.getByRole("region", { name: "Parse" });
  expect(await within(parse).findByText("Couldn't reach the API: Failed to fetch")).toBeInTheDocument();
  expect(within(parse).getByRole("button", { name: "Parse" })).toBeEnabled();
});
