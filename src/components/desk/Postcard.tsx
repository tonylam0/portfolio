"use client"

import { useEffect, useRef, useState, type FormEvent, type Ref } from "react"
import { Goudy_Bookletter_1911, Nothing_You_Could_Do } from "next/font/google"
import { cn } from "@/lib/utils"

const print = Goudy_Bookletter_1911({ preload: false, subsets: ["latin"], weight: "400" })
const hand = Nothing_You_Could_Do({ preload: false, subsets: ["latin"], weight: "400" })

type Status = "idle" | "sending" | "sent" | "error"

const EMAIL = /\S+@\S+\.\S+/

export function Postcard({ card, open, lit }: { card: Ref<HTMLFormElement>; open: boolean; lit: boolean }) {
  const first = useRef<HTMLTextAreaElement>(null)
  const [name, setName] = useState("")
  const [email, setEmail] = useState("")
  const [message, setMessage] = useState("")
  const [status, setStatus] = useState<Status>("idle")
  const [problem, setProblem] = useState("")
  const [tried, setTried] = useState(false)

  useEffect(() => {
    if (!open || !matchMedia("(pointer: fine)").matches) return
    const wait = setTimeout(() => first.current?.focus({ preventScroll: true }), 2000)
    return () => clearTimeout(wait)
  }, [open])

  const missing = {
    message: tried && !message.trim(),
    name: tried && !name.trim(),
    email: tried && !EMAIL.test(email),
  }

  const send = async (e: FormEvent) => {
    e.preventDefault()
    setTried(true)
    if (status === "sending" || !message.trim() || !name.trim() || !EMAIL.test(email)) return
    setStatus("sending")
    setProblem("")
    try {
      const res = await fetch("/api/contact", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: name.trim(), email: email.trim(), message }),
      })
      const data = (await res.json().catch(() => null)) as { ok?: boolean } | null
      if (!res.ok || !data?.ok) throw new Error()
      setStatus("sent")
      setMessage("")
      setTried(false)
    } catch {
      setStatus("error")
      setProblem("That didn't send. Please try again.")
    }
  }

  const sent = status === "sent"
  const note = problem || (missing.message ? "Write a message first." : missing.name ? "Add your name." : missing.email ? "Add a valid email." : "")

  return (
    <div className="postcard-stage" data-open={open || undefined} data-lit={lit || undefined} inert={!open}>
      <form ref={card} className={cn("postcard", print.className)} onSubmit={send} noValidate aria-label="Postcard to Tony">
        <svg className="absolute size-0" aria-hidden>
          <filter id="postcard-ink" x="-3%" y="-10%" width="106%" height="120%" colorInterpolationFilters="sRGB">
            <feTurbulence type="fractalNoise" baseFrequency="0.7" numOctaves="2" seed="4" result="tooth" />
            <feDisplacementMap in="SourceGraphic" in2="tooth" scale="1.3" xChannelSelector="R" yChannelSelector="G" />
            <feGaussianBlur stdDeviation="0.38" result="soaked" />
            <feColorMatrix in="tooth" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  1.9 0 0 0 0" />
            <feComposite in="soaked" operator="in" />
          </filter>
        </svg>
        <p className="postcard-title">Post Card</p>
        <div className="postcard-stamp" aria-hidden>
          Place
          <br />
          stamp
          <br />
          here
        </div>
        {sent ? (
          <svg className="postcard-mark" viewBox="0 0 220 100" aria-hidden>
            <circle cx="50" cy="50" r="44" />
            <circle cx="50" cy="50" r="29" />
            <path id="postmark-arc" d="M 14 50 A 36 36 0 0 1 86 50" stroke="none" />
            <text>
              <textPath href="#postmark-arc" startOffset="50%" textAnchor="middle">
                ROANOKE, VA
              </textPath>
            </text>
            <text x="50" y="54" textAnchor="middle">
              SENT
            </text>
            {[26, 42, 58, 74].map((y) => (
              <path key={y} d={`M 97 ${y} q 15 -9 30 0 t 30 0 t 30 0 t 30 0`} />
            ))}
          </svg>
        ) : null}
        <p className="postcard-hint postcard-hint-message">This space for writing messages</p>
        <p className="postcard-hint postcard-hint-address">This space for the address</p>
        <div className="postcard-rule" aria-hidden />

        <p className={cn(hand.className, "postcard-greeting")}>
          easter egg #3:
          <br />
          you&apos;re the goat, hope you&apos;ve enjoyed checking out my desk setup
        </p>
        <textarea
          ref={first}
          className={cn(hand.className, "postcard-message")}
          aria-label="Your message"
          spellCheck={false}
          aria-invalid={missing.message}
          maxLength={4000}
          value={message}
          onChange={(e) => {
            setMessage(e.target.value)
            if (sent) setStatus("idle")
          }}
        />

        <div className="postcard-address">
          <p>
            <span>To</span>
            <b className={hand.className}>Tony Lam</b>
          </p>
          <label>
            <span>From</span>
            <input className={hand.className} spellCheck={false} aria-invalid={missing.name} autoComplete="name" maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
          </label>
          <label>
            <span>Email</span>
            <input className={hand.className} spellCheck={false} aria-invalid={missing.email} type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
        </div>
        <div className="postcard-foot">
          <button type="submit" disabled={status === "sending"}>
            {status === "sending" ? "Sending..." : "Send"}
          </button>
          <p role="status">{sent ? "Sent. Thank you." : note}</p>
        </div>
      </form>
    </div>
  )
}
