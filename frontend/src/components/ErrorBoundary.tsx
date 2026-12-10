import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("Uncaught UI error:", error, info);
  }

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-[#050505] text-[#F5F5F5] p-6">
          <div className="max-w-md rounded-xl border border-rose-500/40 bg-[#090909] p-6">
            <h1 className="text-lg font-semibold text-rose-400">Something went wrong</h1>
            <p className="mt-2 text-sm text-[#A1A1AA]">{this.state.message}</p>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
