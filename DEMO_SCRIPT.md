# Hackathon demo script

Use the supplied fictional cooperative records. Start with [the checklist](DEMO_CHECKLIST.md) and open separate browser profiles for the farmer, expert and second farmer.

1. Open the dashboard as a guest and show that the public tools are available. Open Support or Profile and show the sign-in prompt before accessing cooperative records. Sign in as `F0001` with a short-lived synthetic account token.
2. Open Assistant, choose Hindi or Hindi-English, and type or say “Indore mandi mein soybean ka rate kya hai?” Show the cited December 1 mandi record. If voice is unavailable, submit the same question as text.
3. Open Market and identify the date, market and commodity before reading the price. Open Weather and show the Indore forecast and its date. All dates use the frozen evaluation clock.
4. Open Crop photo and upload `leaf_too_dark.jpg`. Show the retake prompt. Upload `leaf_clear_synthetic.jpg`, select soybean and request analysis. Show the quality result, the observations if present, and any evidence or explanation for escalation. The synthetic input tests the workflow and cannot establish a diagnosis.
5. Return to Assistant, select English and ask “What disease causes spots on turmeric leaves?” Show the missing-evidence escalation and open the new ticket in Support.
6. In the expert profile, sign in as `S101`, open Support and select that ticket. Move it to review and submit “A field officer should inspect the crop before any treatment.”
7. In the farmer profile, refresh Support. Show the answered ticket, resolution notice and expert response.
8. Sign in as `F0002` in the third profile. Show that the first farmer's photo and ticket are absent from both lists. For an API demonstration, requesting either first-farmer ID as the second farmer returns HTTP 404.

Use the text path for the core demo. The final audit verified live Hindi Sarvam STT/TTS with a synthesized market question, and Playwright exercised a synthetic microphone. Rehearse physical microphone capture on the demo device if you plan to record live. The crop workflow was tested with fixture observations, and the evaluation ran with vision disabled. If live Gemini is available, the photo step may still escalate when observations are uncertain.
