import LegalPage from "@/components/LegalPage";
import { LEGAL } from "@/lib/legal";

export default function Privacy() {
  return (
    <LegalPage title="Privacy Policy">
      <p>
        Lumen is run by {LEGAL.operator}. This page explains what we collect, why, who else sees it,
        and how to delete it. Questions: <a href={`mailto:${LEGAL.contactEmail}`}>{LEGAL.contactEmail}</a>.
      </p>

      <h2>What we collect</h2>
      <ul>
        <li><b>Account:</b> your name, email address, and your password stored only as a one-way hash.</li>
        <li><b>Conversations:</b> the questions you ask, the answers, their sources and timestamps.</li>
        <li><b>Security data:</b> your IP address, used for rate limits and abuse prevention. Counters keyed by
          IP expire within 24 hours; server logs may hold it for up to 30 days.</li>
      </ul>
      <p>We do not use advertising, tracking cookies or third-party analytics, and we never sell your data.
        Your sign-in token is kept in your browser's local storage, not in a cookie.</p>

      <h2>Why we use it</h2>
      <ul>
        <li>To run your account and show your conversation history.</li>
        <li>To answer your questions (see the services below).</li>
        <li>To send the emails you need: confirming your address and resetting your password.</li>
        <li>To keep the service safe and within its free limits.</li>
      </ul>

      <h2>Who else processes your questions</h2>
      <p>To answer, Lumen sends your question, and parts of your conversation for context, to outside services:</p>
      <ul>
        <li><b>The AI model</b>, through NVIDIA's free API (or OpenRouter as a backup). Lumen uses free models, and the companies hosting free
          models may log or train on what they receive. <b>Do not put personal or confidential
          information in your questions.</b></li>
        <li><b>Search and reading services</b>, such as DuckDuckGo, Exa, Tavily and Jina Reader, which receive
          search terms and the addresses of pages to read.</li>
        <li><b>Data sources</b> for specific lookups: Wikipedia, OpenStreetMap, Yahoo Finance, CoinGecko,
          Frankfurter and news feeds.</li>
        <li><b>Our email provider</b>, which receives your email address to deliver our messages.</li>
      </ul>
      <p>Search and page results may be cached for up to 24 hours to save calls. The cache is not linked to your account.</p>

      <h2>How long we keep it</h2>
      <p>Your account and conversations stay until you delete them. Deleting your account removes them at once.
        If we keep backups, deleted data disappears from them within 30 days.</p>

      <h2>Your choices and rights</h2>
      <ul>
        <li>Delete any conversation, or your whole account, from inside the app (Account page).</li>
        <li>Ask us for a copy of your data, or to correct it, by emailing {LEGAL.contactEmail}.</li>
        <li>Depending on where you live, you may have further rights, such as complaining to a data
          protection authority.</li>
      </ul>

      <h2>Security</h2>
      <p>Passwords are hashed, connections are encrypted, and access is rate-limited. No system is perfectly
        secure; if a breach affects your data, we will tell you without undue delay.</p>

      <h2>Children</h2>
      <p>Lumen is not meant for anyone under 16. We do not knowingly collect their data.</p>

      <h2>Changes</h2>
      <p>If this policy changes in a way that matters, we will update the date above and tell signed-in users.</p>
    </LegalPage>
  );
}
