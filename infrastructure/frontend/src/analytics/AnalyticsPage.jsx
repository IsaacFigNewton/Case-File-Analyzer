import { useCallback, useEffect, useState } from "react";
import { Layout } from "../components/Layout.jsx";
import { Banner, Button, Grid, Section } from "../components/ui.jsx";
import { errorMessage, request } from "../lib/api.js";
import { configProblem } from "../lib/config.js";
import { formatNumber, formatTimestamp } from "../lib/format.js";
import { BarCard, ColumnTypesCard, CycleCard, HistogramCard, PcaCard, StatTiles, TimelineCard } from "./cards.jsx";

function runDescription(payload) {
  return [
    `${formatNumber(payload.n_casefiles)} case files`,
    payload.vectorized_at ? `vectorized ${formatTimestamp(payload.vectorized_at)}` : null,
    payload.run_id ? `run ${payload.run_id}` : null,
  ].filter(Boolean).join(" · ");
}

/**
 * GET /visualize, as what to show: {payload, message}. `payload` is undefined when
 * the previous charts should stay (an error), null when there is nothing to chart.
 */
async function fetchVisualization() {
  try {
    const result = await request("GET", "visualize");
    if (result.status === 404) {
      return { payload: null, message: { kind: "info", text: "There are no vectorized case files yet.", link: true } };
    }
    if (!result.ok) return { payload: undefined, message: { kind: "error", text: errorMessage(result) } };
    return { payload: result.body, message: null };
  } catch (error) {
    return { payload: undefined, message: { kind: "error", text: `Couldn't load the charts: ${error.message}` } };
  }
}

/** All chart sections for one GET /visualize payload. */
function Charts({ payload }) {
  const locations = payload.locations || {};
  const temporal = payload.temporal || {};
  const spirals = temporal.spirals || {};
  return (
    <>
      <Section title="Overview">
        <StatTiles payload={payload} />
        <div className="mt-4"><ColumnTypesCard columnTypes={payload.column_types} /></div>
      </Section>

      <Section title="Features">
        <BarCard
          title="Features by group"
          subtitle="Vectorized columns per top-level field group."
          counts={payload.feature_groups}
          unit="features"
          keepLast="Other"
        />
      </Section>

      <Section title="Offenses">
        <Grid>
          <BarCard
            title="Crime against"
            subtitle="NIBRS crime-against category."
            counts={payload.crime_against}
            emptyText="No case file in this run records who the crime was against."
          />
          <BarCard title="Offense types" subtitle="The 10 most common offense types." counts={payload.offense_types} />
        </Grid>
      </Section>

      <Section title="Locations">
        <Grid min={300}>
          <BarCard title="City" counts={locations.city} />
          <BarCard title="Landmark" counts={locations.landmark} />
          <BarCard title="Environment" counts={locations.environment} />
        </Grid>
      </Section>

      <Section title="Evidence and force">
        <Grid>
          <BarCard title="Evidence collected" subtitle="Case files that collected each kind of evidence." counts={payload.evidence_collected} />
          <BarCard title="Suspect force" subtitle="Kinds of force or weapon the suspects used." counts={payload.suspect_force} />
        </Grid>
      </Section>

      <Section title="People and organizations">
        <HistogramCard
          title="Victims and suspects per case file"
          subtitle="How many case files have each count."
          series={payload.agent_counts}
          unit="case files"
        />
      </Section>

      <Section
        title="When"
        lede="Dates and times as the vectorizer encodes them: components, a timeline, and positions on the yearly and daily cycles."
      >
        <Grid>
          <HistogramCard title="Date components" subtitle="Start and end dates together." series={temporal.date_components} unit="dates" />
          <HistogramCard title="Time components" subtitle="Start and end times together." series={temporal.time_components} unit="times" />
        </Grid>
        <div className="mt-5"><TimelineCard spiral={spirals.dates} /></div>
        <Grid className="mt-5">
          <CycleCard kind="dates" spiral={spirals.dates} />
          <CycleCard kind="times" spiral={spirals.times} />
        </Grid>
      </Section>

      <Section title="Similarity">
        <PcaCard pca={payload.pca} />
      </Section>
    </>
  );
}

/**
 * The Visualize button: GET /visualize and draw the payload. The previous charts
 * stay on screen, dimmed, while a new payload loads. Open analytics.html?run to
 * visualize as soon as the page loads.
 */
export function AnalyticsPage({ autoRun = new URLSearchParams(window.location.search).has("run") }) {
  const problem = configProblem();
  const [payload, setPayload] = useState(null);
  const [loading, setLoading] = useState(autoRun && !problem);
  const [message, setMessage] = useState(null); // {kind, text, link}

  const show = useCallback((outcome) => {
    if (outcome.payload !== undefined) setPayload(outcome.payload);
    setMessage(outcome.message);
    setLoading(false);
  }, []);

  const visualize = () => {
    setLoading(true);
    setMessage(null);
    fetchVisualization().then(show);
  };

  useEffect(() => {
    if (!autoRun || problem) return undefined;
    let cancelled = false;
    fetchVisualization().then((outcome) => {
      if (!cancelled) show(outcome);
    });
    return () => {
      cancelled = true;
    };
  }, [autoRun, problem, show]);

  return (
    <Layout
      page="analytics"
      title="Analytics"
      lede="Charts of the vectorized case files: what was extracted, where and when the incidents happened, and how similar the case files are to each other. They show the most recent Vectorize run."
    >
      <div className="mb-6 flex flex-wrap items-center gap-4">
        <Button onClick={visualize} disabled={Boolean(problem) || loading}>{loading ? "Loading…" : "Visualize"}</Button>
        <span className="text-muted" aria-live="polite">{payload ? runDescription(payload) : ""}</span>
      </div>

      {problem && <Banner>{problem}</Banner>}
      {message && (
        <Banner kind={message.kind}>
          {message.text}
          {message.link && <> <a href="index.html">Go to the pipeline page to run Vectorize.</a></>}
        </Banner>
      )}

      <div aria-busy={loading} className="transition-opacity duration-200 aria-busy:opacity-50">
        {payload && <Charts payload={payload} />}
      </div>
    </Layout>
  );
}
