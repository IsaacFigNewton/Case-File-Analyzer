import { Layout } from "../components/Layout.jsx";
import { Banner, Grid } from "../components/ui.jsx";
import { configProblem } from "../lib/config.js";
import { RunPanel } from "./RunPanel.jsx";

export function PipelinePage({ pollIntervalMs }) {
  const problem = configProblem();
  return (
    <Layout
      page="pipeline"
      title="Pipeline"
      lede={
        <>
          Parse turns the raw case files in the case-file bucket&apos;s <code>unparsed/</code> folder into structured
          records. Vectorize turns every parsed record into features for the <a href="analytics.html">analytics page</a>.
          Both run in the background; this page follows them until they finish.
        </>
      }
    >
      {problem && <Banner>{problem}</Banner>}
      <Grid>
        <RunPanel route="parse" enabled={!problem} pollIntervalMs={pollIntervalMs} />
        <RunPanel route="vectorize" enabled={!problem} pollIntervalMs={pollIntervalMs} />
      </Grid>
    </Layout>
  );
}
