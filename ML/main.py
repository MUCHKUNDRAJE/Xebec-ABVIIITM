from fastapi import FastAPI, status
from middleware import FastAPIMiddleware
from model import GrammerModel, ToneModel
from fastapi.responses import JSONResponse
from grammer_detector import GrammarDetectorEnhanced
from tone_detector import ToneClassifier

app = FastAPI()
FastAPIMiddleware(app)
classifier = ToneClassifier()
classifier = ToneClassifier.load("./my_tone_classifier_model")

@app.post('/grammer/detect', response_model=dict)
def check_grammer(request: GrammerModel):
    grammer_instance = GrammarDetectorEnhanced()
    text = request.text

    if not text:
        return JSONResponse(
            status_code = status.HTTP_400_BAD_REQUEST,
            content = {
                "status": "Please provide text",
            }
        )
    
    print(f"Text: {text}")
    corrected_text = grammer_instance.correct(text)
    print(f"Corrected Text: {corrected_text}")
    return JSONResponse(
        status_code = status.HTTP_200_OK,
        content = {
            "status": "Success",
            "corrected_text": corrected_text
        }
    )

@app.post('/tone/detect', response_model=dict)
def detect_tone(request: ToneModel):
    tone = request.text
    if not tone:
        return JSONResponse(
            status_code = status.HTTP_400_BAD_REQUEST,
            content = {
                "status": "Please provide text",
            }
        )
    
    prediction = classifier.predict([tone])[0]
    print(f"Text: {tone}")
    print(f"Predicted Tone: {prediction}")
    return JSONResponse(
        status_code = status.HTTP_200_OK,
        content = {
            "status": "Success",
            "tone": prediction
        }
    )