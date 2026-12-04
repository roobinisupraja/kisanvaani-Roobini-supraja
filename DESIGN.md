# KisanVaani – System Design Note

## 1. Problem Statement

KisanVaani is a multilingual voice assistant designed for farmers. It helps farmers access agricultural information through text and voice interactions in their preferred language.

The system uses specialized AI agents to handle agricultural queries involving crop health, market prices, weather, schemes, finance, inputs, and supply chains.

## 2. System Architecture

The application follows a frontend-backend architecture with specialized AI agents.

- **Frontend:** Next.js and React.
- **Backend:** Python and FastAPI.
- **Agent orchestration:** LangGraph.
- **Structured data:** PostgreSQL.
- **Knowledge retrieval:** Qdrant vector database.
- **Document processing:** OCR using Tesseract.
- **Voice processing:** Sarvam AI.
- **Image analysis:** Gemini integration.

## 3. Multi-Agent Architecture

The system uses an orchestrator to route requests to specialized agents.

The planned specialist domains include:

- Market and mandi prices
- Supply chain and inventory
- Finance and insurance
- Weather
- Agricultural inputs and spraying
- Crop health
- Government schemes

An independent safety validation step checks evidence, confidence, and access permissions before responses are returned.

## 4. Data Management

PostgreSQL is used as the primary source for structured information.

The supplied CSV dataset contains farmer, staff, market, inventory, order, finance, insurance, scheme, and agricultural input information.

Qdrant stores searchable document chunks from the supplied knowledge pack.

Document ingestion includes metadata, language, domain, version, and effective-date handling. OCR is used for scanned documents.

The project uses the assignment's fixed evaluation time: 1 December 2026, 21:30 IST.

## 5. Multilingual Voice Architecture

Sarvam AI is integrated for speech-to-text and text-to-speech.

The intended language coverage includes English, Hindi, Marathi, Tamil, Telugu, and code-mixed Hindi-English.

Text interaction remains available as a fallback.

## 6. Crop Image Analysis

The crop-photo workflow supports JPEG and PNG uploads, image-quality checks, analysis history, and follow-up questions.

Gemini is the configured vision provider. When visual evidence is unavailable or insufficient, the system can request expert assistance rather than making an unsupported diagnosis.

## 7. Security and Safety

The backend uses JWT authentication and role-based access controls.

The design scopes farmer records to their owners and restricts expert and field-officer access according to their permissions.

The safety layer validates supporting evidence and can request clarification or escalate uncertain questions to an expert.

## 8. Frontend

The Next.js application includes:

- Farmer dashboard
- AI assistant
- Crop photo analysis
- Market information
- Weather information
- Government schemes
- Expert support
- Farmer profile

The interface includes multilingual navigation and voice interaction.

## 9. Testing and Evaluation

The repository includes unit and integration test suites for assistant, retrieval, voice, image, and expert-handoff functionality, along with browser tests.

The supplied evaluation dataset contains 54 questions.

Complete end-to-end evaluation, live provider accuracy, and browser verification remain to be performed.

## 10. Current Limitations and Next Steps

- Complete end-to-end testing of the application.
- Verify live speech recognition and speech synthesis.
- Evaluate all supplied questions across languages and domains.
- Validate privacy and role-based access behavior.
- Complete Docker-based deployment and CI/CD requirements.
- Document infrastructure and per-question cost estimates.
- Prepare a phone-sized and desktop-sized demonstration.

The implementation and testing status should be updated as each milestone is verified.