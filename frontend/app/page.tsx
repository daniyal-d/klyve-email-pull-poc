"use client";

import { SignInButton, SignUpButton, SignedIn, SignedOut, useUser } from "@clerk/nextjs";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { Mail } from "lucide-react";

export default function Home() {
  const { isSignedIn, isLoaded } = useUser();
  const router = useRouter();

  // Redirect to dashboard if already signed in
  useEffect(() => {
    if (isLoaded && isSignedIn) {
      router.push("/dashboard");
    }
  }, [isLoaded, isSignedIn, router]);

  // Show loading while checking auth
  if (!isLoaded) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="animate-pulse text-[var(--color-text-muted)]">Loading...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="card max-w-md w-full text-center">
        <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-[var(--color-accent)] to-[var(--color-accent-light)] flex items-center justify-center mx-auto mb-6">
          <Mail className="w-8 h-8 text-black" />
        </div>
        
        <h1 className="text-2xl font-bold mb-2">Klyve</h1>
        <p className="text-[var(--color-text-secondary)] mb-8">
          Email extraction POC
        </p>

        <SignedOut>
          <div className="flex flex-col gap-3">
            <SignInButton mode="modal">
              <button className="btn btn-primary w-full">Sign In</button>
            </SignInButton>
            <SignUpButton mode="modal">
              <button className="btn btn-secondary w-full">Create Account</button>
            </SignUpButton>
          </div>
        </SignedOut>

        <SignedIn>
          <button 
            onClick={() => router.push("/dashboard")}
            className="btn btn-primary w-full"
          >
            Go to Dashboard
          </button>
        </SignedIn>
      </div>
    </div>
  );
}
