"use client";

import { SignUp, useSignUp } from "@clerk/nextjs";
import { useState, useEffect } from "react";
import { AlertCircle, Mail } from "lucide-react";

export default function SignUpPage() {
  const { signUp } = useSignUp();
  const [showGmailWarning, setShowGmailWarning] = useState(false);
  const [emailValue, setEmailValue] = useState("");

  // Monitor the email field for @gmail.com addresses
  useEffect(() => {
    // Check periodically for email input changes
    const checkEmail = () => {
      const emailInput = document.querySelector(
        'input[name="emailAddress"]'
      ) as HTMLInputElement;
      if (emailInput) {
        const email = emailInput.value.toLowerCase();
        if (email.endsWith("@gmail.com") && email !== emailValue) {
          setEmailValue(email);
          setShowGmailWarning(true);
        } else if (!email.endsWith("@gmail.com") && showGmailWarning) {
          setShowGmailWarning(false);
        }
      }
    };

    const interval = setInterval(checkEmail, 500);
    return () => clearInterval(interval);
  }, [emailValue, showGmailWarning]);

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-md">
        {/* Gmail warning overlay */}
        {showGmailWarning && (
          <div className="mb-6 p-4 rounded-xl bg-[var(--color-warning)]/10 border border-[var(--color-warning)]/30">
            <div className="flex items-start gap-3">
              <AlertCircle className="w-5 h-5 text-[var(--color-warning)] mt-0.5 shrink-0" />
              <div>
                <h3 className="font-medium text-[var(--color-warning)] mb-1">
                  Gmail Address Detected
                </h3>
                <p className="text-sm text-[var(--color-text-secondary)] mb-3">
                  To access your Gmail emails, please sign up using the
                  &quot;Continue with Google&quot; button below. This allows us to securely
                  connect to your Gmail account.
                </p>
                <div className="flex items-center gap-2 text-sm text-[var(--color-text-muted)]">
                  <Mail className="w-4 h-4" />
                  <span>OAuth is required for Gmail access</span>
                </div>
              </div>
            </div>
          </div>
        )}

        <SignUp
          appearance={{
            elements: {
              rootBox: "w-full",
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
          path="/sign-up"
          signInUrl="/sign-in"
        />
      </div>
    </div>
  );
}

