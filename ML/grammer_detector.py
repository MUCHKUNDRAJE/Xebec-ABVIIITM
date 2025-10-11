from gramformer import Gramformer

class GrammarDetectorEnhanced:
    def __init__(self):
        self.tool = Gramformer(models=1, use_gpu=True)
    
    def correct(self, text):
        corrected_sentences = self.tool.correct(text, max_candidates=1)
        if corrected_sentences:
            return next(iter(corrected_sentences))
        return text