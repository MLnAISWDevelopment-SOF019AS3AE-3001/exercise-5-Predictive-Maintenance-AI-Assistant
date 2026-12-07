"use client";

import { FormEvent, useState } from "react";

type TraceStep = {
  tool: string;
  arguments: Record<string, unknown>;
  result: string;
  is_error: boolean;
};

type Turn = {
  mode: string;
  question: string;
  answer: string;
  trace: TraceStep[];
  error?: string;
};

type HistoryMessage = {
  role: "user" | "assistant";
  content: string;
};

const MODES = [
  { id: "estimate", label: "Estimate" },
  { id: "model-alone", label: "Model alone" },
] as const;

export default function ChatPage() {
  const [mode, setMode] = useState<(typeof MODES)[number]["id"]>("estimate");
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (!text || pending) return;
    const history: HistoryMessage[] = [];
    let historyLength = 0;
    for (const turn of [...turns].reverse()) {
      if (turn.mode !== mode || turn.error) continue;
      const previous: HistoryMessage[] = [
        { role: "user", content: turn.question.slice(0, 4000) },
        { role: "assistant", content: turn.answer.slice(0, 4000) },
      ].filter((message) => message.content.length > 0) as HistoryMessage[];
      const length = previous.reduce((total, message) => total + message.content.length, 0);
      if (history.length + previous.length > 20 || historyLength + length > 20000) break;
      history.unshift(...previous);
      historyLength += length;
    }
    setPending(true);
    try {
      const response = await fetch("/api/chat/query", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ question: text, mode, history }),
      });
      const payload = await response.json();
      if (!response.ok) {
        const detail =
          typeof payload?.detail === "string"
            ? payload.detail
            : "The agent could not answer.";
        setTurns((current) => [
          ...current,
          { mode, question: text, answer: "", trace: [], error: detail },
        ]);
        return;
      }
      setTurns((current) => [
        ...current,
        {
          mode,
          question: text,
          answer: payload.answer ?? "",
          trace: payload.trace ?? [],
        },
      ]);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Request failed";
      setTurns((current) => [
        ...current,
        { mode, question: text, answer: "", trace: [], error: message },
      ]);
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="space-y-6">
      <div className="space-y-2">
        <h1 className="font-serif text-3xl font-semibold tracking-tight">Chat</h1>
        <p className="text-muted-foreground">
          Estimate uses the trained machine-failure model and calculates an
          educational maintenance priority. Model alone has no tools.
          The first answer may take a few minutes.
        </p>
      </div>
      <p className="text-muted-foreground text-sm">
        For a prediction, include type (L, M, or H), air temperature (K),
        process temperature (K), rotational speed (RPM), torque (Nm), and tool
        wear (minutes). You can provide missing values in a follow-up message.
        For a different machine, start with &quot;New machine assessment:&quot;.
        Results are educational estimates from synthetic data, not a guarantee
        that a machine is safe.
      </p>
      <form onSubmit={onSubmit} className="space-y-4">
        <fieldset className="space-y-2">
          <legend className="text-sm font-medium">Mode</legend>
          <div className="flex flex-wrap gap-2">
            {MODES.map((item) => (
              <label
                key={item.id}
                className="border-input bg-card flex items-center gap-2 rounded-md border px-3 py-2 text-sm"
              >
                <input
                  type="radio"
                  name="mode"
                  value={item.id}
                  checked={mode === item.id}
                  disabled={pending}
                  onChange={() => setMode(item.id)}
                />
                {item.label}
              </label>
            ))}
          </div>
        </fieldset>
        <label className="block text-sm font-medium" htmlFor="question">
          Question
        </label>
        <textarea
          id="question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          rows={5}
          required
          maxLength={4000}
          disabled={pending}
          placeholder="Type L, air temperature 300.5 K, process temperature 310.2 K, speed 1500 RPM, torque 45.5 Nm, tool wear 120 minutes. What does the model predict?"
          className="border-input bg-card w-full rounded-md border px-3 py-2"
        />
        <button
          type="submit"
          disabled={pending}
          className="bg-primary text-primary-foreground h-10 rounded-md px-4 text-sm font-medium disabled:opacity-60"
        >
          {pending ? "Waiting for the answer…" : "Ask"}
        </button>
      </form>
      <ol className="space-y-4" aria-live="polite">
        {turns.map((turn, index) => (
          <li key={`${turn.mode}-${index}`} className="bg-card space-y-3 rounded-2xl border p-5">
            <p className="text-muted-foreground text-sm">{turn.mode}</p>
            <p className="font-medium">{turn.question}</p>
            {turn.error ? (
              <p className="text-destructive">{turn.error}</p>
            ) : (
              <p className="whitespace-pre-wrap">{turn.answer}</p>
            )}
            <h2 className="text-sm font-medium">Tool trace</h2>
            <pre className="bg-muted overflow-x-auto rounded-md p-3 text-xs">
              {JSON.stringify(turn.trace, null, 2)}
            </pre>
          </li>
        ))}
      </ol>
    </section>
  );
}
