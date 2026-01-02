import type { Metadata } from "next";
import {
  ClerkProvider,
  SignedIn,
  UserButton,
} from "@clerk/nextjs";
import "./globals.css";

export const metadata: Metadata = {
  title: "Klyve",
  description: "Extract and organize your networking emails",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <ClerkProvider
      appearance={{
        variables: {
          colorPrimary: "#f5a623",
          colorBackground: "#1a1a1a",
          colorInputBackground: "#242424",
          colorInputText: "#fafafa",
          colorText: "#fafafa",
          colorTextSecondary: "#a0a0a0",
          colorDanger: "#ef4444",
          colorSuccess: "#22c55e",
          colorWarning: "#eab308",
        },
        elements: {
          formButtonPrimary: "bg-[#f5a623] hover:bg-[#ffc857] text-black",
          card: "bg-[#1a1a1a] border border-[#2e2e2e]",
          headerTitle: "text-[#fafafa]",
          headerSubtitle: "text-[#a0a0a0]",
          socialButtonsBlockButton: "bg-[#242424] border-[#2e2e2e] text-[#fafafa] hover:bg-[#2e2e2e]",
          formFieldLabel: "text-[#a0a0a0]",
          formFieldInput: "bg-[#242424] border-[#2e2e2e] text-[#fafafa]",
          footerActionLink: "text-[#f5a623]",
        },
      }}
    >
      <html lang="en">
        <head>
          <link
            href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Playfair+Display:wght@400;500;600;700&display=swap"
            rel="stylesheet"
          />
        </head>
        <body className="min-h-screen">
          <SignedIn>
            <header className="fixed top-0 left-0 right-0 z-50 border-b border-[var(--color-border)] bg-[var(--color-bg)]/80 backdrop-blur-lg">
              <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
                <a href="/dashboard" className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[var(--color-accent)] to-[var(--color-accent-light)] flex items-center justify-center">
                    <span className="text-black font-bold text-sm">K</span>
                  </div>
                  <span className="font-semibold text-lg tracking-tight">Klyve</span>
                </a>
                
                <UserButton 
                  appearance={{
                    elements: {
                      avatarBox: "w-9 h-9",
                    },
                  }}
                />
              </div>
            </header>
          </SignedIn>
          
          <main>
            {children}
          </main>
        </body>
      </html>
    </ClerkProvider>
  );
}

