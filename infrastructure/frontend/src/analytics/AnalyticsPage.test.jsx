import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import Plotly from "plotly.js-dist-min";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { setConfig } from "../lib/config.js";
import { fakeApi } from "../test/fakeApi.js";
import payload from "../test/fixtures/visualize-payload.json";
import { ThemeProvider } from "../theme/ThemeProvider.jsx";
import { AnalyticsPage } from "./AnalyticsPage.jsx";

// Plotly can't draw in jsdom; record what it would have drawn instead.
vi.mock("plotly.js-dist-min", () => ({ default: { react: vi.fn(async () => {}), purge: vi.fn() } }));

beforeEach(() => {
  setConfig({ apiEndpoint: "/api" });
  vi.mocked(Plotly.react).mockClear();
});
afterEach(() => vi.unstubAllGlobals());

function renderPage({ autoRun = false, api = fakeApi({ payload }) } = {}) {
  vi.stubGlobal("fetch", api.fetch);
  const view = render(
    <ThemeProvider>
      <AnalyticsPage autoRun={autoRun} />
    </ThemeProvider>,
  );
  return { ...view, api, user: userEvent.setup() };
}

test("Visualize draws every section from the payload, each chart with a table", async () => {
  const { user, container } = renderPage();
  expect(screen.queryByText("Overview")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Visualize" }));

  for (const name of ["Overview", "Features", "Offenses", "Locations", "Evidence and force", "People and organizations", "When", "Similarity"]) {
    expect(await screen.findByRole("heading", { level: 2, name })).toBeInTheDocument();
  }
  expect(screen.getByText(/^5 case files · vectorized/)).toBeInTheDocument();
  expect(screen.getByText("763")).toBeInTheDocument(); // features tile
  expect(screen.getByText("No case file in this run records who the crime was against.")).toBeInTheDocument();

  const charts = screen.getAllByRole("img").filter((node) => node.classList.contains("w-full"));
  await vi.waitFor(() => expect(Plotly.react).toHaveBeenCalledTimes(charts.length));
  // one table view per Plotly card (small multiples share their card's table)
  expect(container.querySelectorAll("details").length).toBeGreaterThanOrEqual(10);

  const [, traces, layout] = vi.mocked(Plotly.react).mock.calls.find(([, , l]) => l.height > 300 && l.xaxis.title?.text?.startsWith("PC1"));
  expect(traces[0].x).toHaveLength(payload.pca.points.length);
  expect(layout.paper_bgcolor).toBe("#ffffff");
});

test("?run visualizes on load", async () => {
  const { api } = renderPage({ autoRun: true });
  expect(await screen.findByRole("heading", { level: 2, name: "Similarity" })).toBeInTheDocument();
  expect(api.fetch).toHaveBeenCalledTimes(1);
});

test("404 says there is nothing to chart yet and links to the pipeline page", async () => {
  const { user } = renderPage({ api: fakeApi({ payload: null }) });
  await user.click(screen.getByRole("button", { name: "Visualize" }));
  const note = await screen.findByRole("status");
  expect(note).toHaveTextContent("There are no vectorized case files yet.");
  expect(screen.getByRole("link", { name: "Go to the pipeline page to run Vectorize." })).toHaveAttribute("href", "index.html");
});

test("an API error is shown and the previous charts stay", async () => {
  const api = fakeApi({ payload });
  const { user } = renderPage({ api });
  await user.click(screen.getByRole("button", { name: "Visualize" }));
  await screen.findByRole("heading", { level: 2, name: "Similarity" });

  api.fetch.mockResolvedValueOnce({ status: 500, ok: false, json: async () => ({ message: "internal error" }) });
  await user.click(screen.getByRole("button", { name: "Visualize" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("The API returned 500: internal error.");
  expect(screen.getByRole("heading", { level: 2, name: "Similarity" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Visualize" })).toBeEnabled();
});

test("without config.json the button is disabled", () => {
  setConfig(null);
  renderPage({ autoRun: true });
  expect(screen.getByRole("alert")).toHaveTextContent("config.json is missing");
  expect(screen.getByRole("button", { name: "Visualize" })).toBeDisabled();
});
