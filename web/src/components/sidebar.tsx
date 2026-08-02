"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { MessageSquare, StickyNote, LayoutDashboard, Users, Package, Receipt, Settings } from "lucide-react";
import { cn } from "@/lib/utils";
import { Separator } from "@/components/ui/separator";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";

const navItems = [
  { href: "/chat", label: "AI 채팅", icon: MessageSquare, enabled: true },
  { href: "/memos", label: "매장 메모", icon: StickyNote, enabled: true },
  { href: "/dashboard", label: "대시보드", icon: LayoutDashboard, enabled: false },
  { href: "/customers", label: "고객 관리", icon: Users, enabled: false },
  { href: "/inventory", label: "재고 관리", icon: Package, enabled: false },
  { href: "/sales", label: "매출장", icon: Receipt, enabled: false },
];

const bottomItems = [
  { href: "/settings", label: "설정", icon: Settings, enabled: false },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <TooltipProvider delay={0}>
      <aside className="flex w-56 flex-col border-r bg-muted/30">
        <div className="p-4">
          <h2 className="text-lg font-bold">Crop-Dock</h2>
        </div>
        <Separator />
        <nav className="flex flex-1 flex-col gap-1 p-2">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = pathname.startsWith(item.href);

            if (!item.enabled) {
              return (
                <Tooltip key={item.href}>
                  <TooltipTrigger className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted-foreground/50 cursor-not-allowed">
                    <Icon className="size-4" />
                    {item.label}
                  </TooltipTrigger>
                  <TooltipContent side="right">준비 중</TooltipContent>
                </Tooltip>
              );
            }

            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors",
                  active ? "bg-primary/10 text-primary font-medium" : "text-muted-foreground hover:bg-muted hover:text-foreground",
                )}
              >
                <Icon className="size-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <Separator />
        <div className="p-2">
          {bottomItems.map((item) => {
            const Icon = item.icon;
            return (
              <Tooltip key={item.href}>
                <TooltipTrigger className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted-foreground/50 cursor-not-allowed">
                  <Icon className="size-4" />
                  {item.label}
                </TooltipTrigger>
                <TooltipContent side="right">준비 중</TooltipContent>
              </Tooltip>
            );
          })}
        </div>
      </aside>
    </TooltipProvider>
  );
}
