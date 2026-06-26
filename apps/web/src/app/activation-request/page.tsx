import { ActivationRequestClient } from "./activation-request-client";

export const metadata = {
  title: "Request institution activation",
  robots: { index: false, follow: false },
};

export default function ActivationRequestPage() {
  return <ActivationRequestClient />;
}
