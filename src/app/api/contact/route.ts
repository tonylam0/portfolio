import { NextResponse } from "next/server"
import { Resend } from "resend"
import { z } from "zod"

const schema = z.object({
  name: z.string().trim().min(1).max(120),
  email: z.string().trim().pipe(z.email()),
  message: z.string().trim().min(1).max(4000),
})

function fail(status: number, error: string) {
  return NextResponse.json({ ok: false, error }, { status })
}

function sender() {
  const address = (process.env.CONTACT_FROM_EMAIL || "onboarding@resend.dev").trim().replace(/[=;,]+$/, "").trim()
  if (/<[^>]+>/.test(address)) return address
  return `${process.env.CONTACT_FROM_NAME || "Portfolio"} <${address}>`
}

export async function POST(req: Request) {
  const parsed = schema.safeParse(await req.json().catch(() => null))
  if (!parsed.success) return fail(400, "Invalid message")
  const { name, email, message } = parsed.data

  const { RESEND_API_KEY, CONTACT_TO_EMAIL } = process.env
  if (!RESEND_API_KEY || !CONTACT_TO_EMAIL) {
    console.error("RESEND_API_KEY and CONTACT_TO_EMAIL must both be set")
    return fail(500, "Could not send the message")
  }

  try {
    const { error } = await new Resend(RESEND_API_KEY).emails.send({
      from: sender(),
      to: [CONTACT_TO_EMAIL],
      subject: `Portfolio contact from ${name}`,
      replyTo: email,
      text: `New portfolio contact message\n\nFrom: ${name}\nEmail: ${email}\n\nMessage:\n${message.replace(/\r\n/g, "\n")}\n`,
    })
    if (error) throw new Error(error.message)
    return NextResponse.json({ ok: true })
  } catch (error) {
    console.error(error)
    return fail(500, "Could not send the message")
  }
}
