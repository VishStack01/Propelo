import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { Slot } from "radix-ui"

import { cn } from "@/lib/utils"

/* Propelo's glossy pills (service/public/gel.css, shared with the website). One pink button on a screen; lavender is
   something a bot can do for you; paper is everything else; ghost is a quiet action beside them. */
const buttonVariants = cva(
  "[&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        default: "gel gel-pink",
        outline: "gel",
        bot: "gel gel-lav",
        destructive: "gel gel-red",
        ghost: "inline-flex shrink-0 cursor-pointer items-center justify-center gap-2 rounded-full font-semibold whitespace-nowrap transition-colors hover:bg-[color-mix(in_srgb,var(--ll-ink)_8%,transparent)] active:bg-[color-mix(in_srgb,var(--ll-ink)_14%,transparent)] disabled:cursor-default disabled:opacity-55",
      },
      size: { default: "h-10 px-5 text-[15px]", sm: "gel-s h-8 px-3.5 text-[14px]", lg: "gel-l h-12 px-7 text-[17px]", "icon-sm": "gel-s size-8 p-0" },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
)

function Button({ className, variant, size, asChild = false, ...props }: React.ComponentProps<"button"> & VariantProps<typeof buttonVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot.Root : "button"
  return <Comp data-slot="button" className={cn(buttonVariants({ variant, size }), className)} {...props} />
}

export { Button, buttonVariants }
