export function AuthLoadingScreen() {
  return (
    <main
      id="main-content"
      data-testid="auth-loading-screen"
      aria-live="polite"
      className="flex-1 flex items-center justify-center bg-[#050505] p-8"
    >
      <div className="max-w-sm text-center space-y-3">
        <div className="mx-auto h-7 w-7 rounded-full border-2 border-[#262626] border-t-[#F5F5F5] animate-spin motion-reduce:animate-none" />
        <h1 className="text-2xl font-semibold tracking-tight text-[#F5F5F5]">LostLens</h1>
        <p className="text-xs text-[#A1A1AA]">Lost less. Found faster.</p>
        <p className="text-[11px] text-[#71717A]">Restoring session...</p>
      </div>
    </main>
  );
}