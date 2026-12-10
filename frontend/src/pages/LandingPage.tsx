import { useEffect } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, CheckCircle2, Compass, ShieldCheck, Sparkles } from "lucide-react";
import { useAuth } from "../context/AuthContext";

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Report Lost or Found Items",
    body: "Submit structured item details, photos, campus zone, and private verification clues kept strictly hidden from public views.",
  },
  {
    step: "02",
    title: "Multimodal Visual & Semantic Analysis",
    body: "Background intelligence extracts visible attributes, item types, colors, and 768-dimensional semantic vectors safely.",
  },
  {
    step: "03",
    title: "Explainable Multi-Signal Matching",
    body: "Ranked candidate detection weighs text semantics, category, color, location, and timeframe while clearly disclosing uncertainty.",
  },
  {
    step: "04",
    title: "Private Ownership Verification & Handover",
    body: "Claims are verified against private clues with campus administrator review before scheduling a safe, dual-confirmed handover.",
  },
];

export function LandingPage() {
  const { clearJustLoggedOut } = useAuth();

  useEffect(() => {
    clearJustLoggedOut();
  }, [clearJustLoggedOut]);

  function scrollToHowItWorks() {
    const el = document.getElementById("how-it-works");
    if (el && typeof el.scrollIntoView === "function") {
      el.scrollIntoView({ behavior: "smooth" });
    }
  }

  return (
    <main id="main-content" className="flex-1 bg-[#050505] text-[#F5F5F5]">
      <section className="relative overflow-hidden border-b border-[#1D1D1D]">
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center opacity-40">
          <div className="h-[420px] w-[420px] rounded-full border border-[#1D1D1D] animate-pulse motion-reduce:animate-none" />
          <div className="absolute h-[620px] w-[620px] rounded-full border border-[#141414]" />
        </div>

        <div className="relative mx-auto max-w-5xl px-6 py-24 sm:py-32 text-center space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#262626] bg-[#090909] px-3.5 py-1 text-xs text-[#A1A1AA]">
            <Sparkles className="h-3.5 w-3.5 text-[#F5F5F5]" />
            <span>AI-powered Lost &amp; Found intelligence platform</span>
          </div>

          <h1 className="text-4xl sm:text-5xl font-semibold tracking-tight text-[#F5F5F5]">
            LostLens
          </h1>
          <p className="text-lg text-[#A1A1AA]">Lost less. Found faster.</p>
          <p className="mx-auto max-w-2xl text-sm text-[#71717A] leading-relaxed">
            Connect lost belongings with found reports across campus using multimodal visual
            understanding, semantic matching, private ownership verification, and coordinated
            handovers.
          </p>

          <div className="pt-2 flex flex-wrap items-center justify-center gap-3">
            <Link
              to="/register"
              className="inline-flex items-center gap-2 rounded-lg bg-[#F5F5F5] px-5 py-2.5 text-sm font-medium text-[#050505] hover:bg-[#E5E5E5] transition"
            >
              Get Started <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/login"
              className="inline-flex items-center gap-2 rounded-lg border border-[#262626] bg-[#090909] px-5 py-2.5 text-sm font-medium text-[#F5F5F5] hover:bg-[#161616] transition"
            >
              Login
            </Link>
            <button
              type="button"
              onClick={scrollToHowItWorks}
              className="inline-flex items-center gap-2 rounded-lg border border-[#1D1D1D] bg-transparent px-4 py-2.5 text-sm text-[#A1A1AA] hover:text-[#F5F5F5] hover:border-[#262626] transition"
            >
              <Compass className="h-4 w-4" /> Explore How It Works
            </button>
          </div>
        </div>
      </section>

      <section id="how-it-works" className="mx-auto max-w-5xl px-6 py-16 space-y-8">
        <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#1D1D1D] pb-4">
          <div>
            <h2 className="text-xl font-medium tracking-tight text-[#F5F5F5]">How It Works</h2>
            <p className="text-xs text-[#71717A]">
              Privacy-first verification from initial report to confirmed handover
            </p>
          </div>
          <span className="inline-flex items-center gap-1.5 text-xs text-[#A1A1AA]">
            <ShieldCheck className="h-4 w-4" /> Private identifying clues stay confidential
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {WORKFLOW_STEPS.map((item) => (
            <div
              key={item.step}
              className="rounded-2xl border border-[#262626] bg-[#090909] p-6 space-y-2 hover:border-[#3F3F46] transition"
            >
              <div className="flex items-center justify-between text-xs text-[#71717A]">
                <span className="font-mono text-[#A1A1AA]">{item.step}</span>
                <CheckCircle2 className="h-3.5 w-3.5 text-[#71717A]" />
              </div>
              <h3 className="text-sm font-medium text-[#F5F5F5]">{item.title}</h3>
              <p className="text-xs text-[#71717A] leading-relaxed">{item.body}</p>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}