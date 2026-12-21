import "@fontsource-variable/inter/index.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
import "./globals.css";
import "./forms.css";
import "./workspace.css";
export const metadata = {
  title: "VULNEX AI — Discover. Verify. Secure.",
  description:
    "Inventory source files, review existing security findings and build evidence-based reports.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <script
          dangerouslySetInnerHTML={{
            __html:
              "try{if(localStorage.getItem('theme')==='dark')document.documentElement.dataset.theme='dark'}catch{}",
          }}
        />
        {children}
      </body>
    </html>
  );
}
