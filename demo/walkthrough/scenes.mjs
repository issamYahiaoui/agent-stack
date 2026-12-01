// The walkthrough script: one scene per step of the tour, with its on-screen caption.
import { readFileSync } from "node:fs";

const read = (path) => readFileSync(path, "utf8");
const strip = (text) => text.replace(/\u001b\[[0-9;]*m/g, "");
const tour = strip(read("docs/examples/tour-output.txt")).split("\n");
const trajectory = JSON.parse(read("docs/examples/stack-tour.json"));
const step = (name) => JSON.stringify(trajectory.steps.find((s) => s.name === name), null, 2);
const lines = (from, to) => tour.slice(from, to).join("\n");
const at = (needle) => tour.findIndex((l) => l.includes(needle));

export const scenes = [
  {
    title: "The whole series running together from one compose file",
    text: "docker compose up\n\n  beacon      Beacon: OpenTelemetry collector, Tempo, Grafana dashboards\n  tape        Tape: replays recorded LLM traffic\n  ledger      Ledger: memory over MCP (+ Postgres)\n  gatekeeper  Gatekeeper: the retriever (+ Qdrant)\n  shootout    Shootout: the agent, with Countersign and Tailor inside\n  stack       this repo: smoke test, then the tour request\n  trail       Trail: scores the trajectory the tour wrote",
    caption: "One request goes through every service. This walkthrough follows it from start to finish.",
    seconds: 9,
  },
  {
    title: "1. Smoke test: every service answers",
    text: lines(0, at("run completed")),
    caption: "The stack service waits until each component's health endpoint returns 200.",
    seconds: 8,
  },
  {
    title: "2. Shootout runs the agent; Ledger recalls over MCP",
    text: step("recall"),
    caption: "The agent's first tool call goes to Ledger over MCP. Memory m-7 says the opposite of m-12.",
    seconds: 10,
  },
  {
    title: "3. Gatekeeper's retriever, called as a tool",
    text: step("retrieve"),
    caption: "The retriever returns the chunk the answer must cite, with its source document.",
    seconds: 8,
  },
  {
    title: "4. A destructive call, behind Countersign",
    text: step("forget"),
    caption: "Forgetting m-7 needs an approval signed over the exact arguments. The stamp is verified before Ledger runs it.",
    seconds: 11,
  },
  {
    title: "5. Tailor fits the context; Tape replays the LLM call",
    text: JSON.stringify({ model: trajectory.model, usage: trajectory.usage, final_answer: trajectory.final_answer }, null, 2),
    caption: "The prompt is trimmed to the token budget by whole records. The completion is a recorded one, so two runs match exactly.",
    seconds: 11,
  },
  {
    title: "6. The checks the tour makes",
    text: lines(at("run completed") - 1, tour.length),
    caption: "Each component's part is checked from the C1 trajectory and from the trace.",
    seconds: 11,
  },
  {
    title: "7. The same request in Beacon",
    image: "docs/screenshots/trace.png",
    imageStyle: "height:500px",
    caption: "One trace: the stack's root span, Shootout's invoke_agent, MCP calls into Ledger, the retriever, and the chat call through Tape.",
    seconds: 11,
  },
  {
    title: "8. GenAI spans on the dashboard",
    image: "docs/screenshots/dashboard.png",
    imageStyle: "height:500px",
    caption: "The provisioned dashboard lists tool calls and LLM calls by their GenAI semantic-convention names.",
    seconds: 9,
  },
  {
    title: "9. Trail scores the trajectory",
    text: strip(read("docs/examples/trail-output.txt")),
    caption: "Trail asserts what the agent did, not only what it said.",
    seconds: 8,
  },
  {
    title: "Run it yourself",
    text: "git clone https://github.com/issamYahiaoui/agent-stack\ncd agent-stack\nmake up-stubs        # every sibling replaced by its contract stub\n\n# with the published sibling images:\nmake up",
    caption: "Without the sibling images, the contract stubs stand in for them. The checks are the same.",
    seconds: 8,
  },
];
