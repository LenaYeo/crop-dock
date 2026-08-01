"use client";

import { Button } from "@/components/ui/button";
import { type AuthUser, logout } from "@/lib/auth";
import { LogOut } from "lucide-react";

export function Topbar({ user }: { user: AuthUser }) {
  return (
    <header className="flex h-14 items-center justify-between border-b px-4">
      <span className="font-semibold">{user.store.store_name}</span>
      <div className="flex items-center gap-3">
        <span className="text-sm text-muted-foreground">{user.name}</span>
        <Button variant="ghost" size="icon-sm" onClick={logout}>
          <LogOut className="size-4" />
        </Button>
      </div>
    </header>
  );
}
