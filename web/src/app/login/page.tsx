import { Card } from "@/components/ui/card";
import { LoginForm } from "@/components/login-form";

export default function LoginPage() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-muted/40">
      <Card className="w-full max-w-sm p-6">
        <h1 className="mb-6 text-center text-2xl font-bold">Crop-Dock</h1>
        <LoginForm />
      </Card>
    </div>
  );
}
