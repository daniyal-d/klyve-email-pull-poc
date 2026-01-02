"use client";

import { SignIn } from "@clerk/nextjs";

export default function SignInPage() {
  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <SignIn
        appearance={{
          elements: {
            rootBox: "w-full max-w-md",
            card: "bg-[var(--color-bg-secondary)] border border-[var(--color-border)] shadow-none",
            headerTitle: "text-[var(--color-text)]",
            headerSubtitle: "text-[var(--color-text-secondary)]",
            socialButtonsBlockButton:
              "bg-[var(--color-bg-tertiary)] border-[var(--color-border)] text-[var(--color-text)] hover:bg-[var(--color-border)]",
            formFieldLabel: "text-[var(--color-text-secondary)]",
            formFieldInput:
              "bg-[var(--color-bg-tertiary)] border-[var(--color-border)] text-[var(--color-text)]",
            formButtonPrimary:
              "bg-[var(--color-accent)] hover:bg-[var(--color-accent-light)] text-black",
            footerActionLink: "text-[var(--color-accent)]",
            identityPreviewEditButton: "text-[var(--color-accent)]",
          },
        }}
        routing="path"
        path="/sign-in"
        signUpUrl="/sign-up"
      />
    </div>
  );
}

