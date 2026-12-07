import Link from "next/link";

export default function HomePage() {
  return (
    <section className="bg-card space-y-6 rounded-3xl border p-8 shadow-sm md:p-12">
      <div className="space-y-3">
        <h1 className="font-serif text-4xl font-semibold tracking-tight sm:text-5xl">
          Predictive Maintenance AI Assistant
        </h1>
        <p className="text-muted-foreground text-lg">
          Ask about machine measurements and get a failure estimate from our
          trained predictive-maintenance model.
        </p>
      </div>
      <p className="text-muted-foreground">
        Estimate gives the agent access to the prediction and maintenance-priority
        tools. Model alone answers without tools. You can see the tool calls and returned
        results below each answer.
      </p>
      <p className="text-muted-foreground">
        The model was trained on synthetic data. Its results are educational
        estimates and cannot guarantee machine safety or predict a failure date.
        Do not enter personal or confidential information.
      </p>
      <Link href="/chat" className="bg-primary text-primary-foreground inline-flex h-12 items-center rounded-md px-6 text-base font-medium">
        Open the chat
      </Link>
    </section>
  );
}
