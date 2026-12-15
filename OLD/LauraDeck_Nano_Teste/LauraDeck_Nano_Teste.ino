// LauraDeck Nano - teste de solda
// Abra o Monitor Serial em 115200 baud. Gire cada pot e aperte cada botao:
// o monitor diz qual pino reagiu, assim voce descobre a ordem real.

// Ordem fisica descoberta no primeiro teste (posicao no painel -> pino soldado)
const byte POTS[4] = {A0, A1, A3, A5};  // pots 3 e 4 ressoldados em A3 e A5
const char* NOME_POT[4] = {"Pot 1 (A0)", "Pot 2 (A1)", "Pot 3 (A3)", "Pot 4 (A5)"};
// Todos diminuiam girando para a direita (pot 4 tambem, depois de ressoldado)
const bool INVERTE_POT[4] = {true, true, true, true};

const byte BTNS[11] = {11, 10, 8, 7, 9, 4, 6, 12, 5, 2, 3};
const char* NOME_BTN[11] = {
  "Botao 1 (D11)", "Botao 2 (D10)", "Botao 3 (D8)", "Botao 4 (D7)",
  "Botao 5 (D9)", "Botao 6 (D4)", "Botao 7 (D6)", "Botao 8 (D12)",
  "Botao 9 (D5)", "MODE (D2)", "SHIFT (D3)"
};

int lerPot(byte i) {
  int v = analogRead(POTS[i]);
  return INVERTE_POT[i] ? 1023 - v : v;
}

const int LIMIAR_POT = 8;        // ignora ruido pequeno do pot
const unsigned long DEBOUNCE = 25;

int ultimoPot[4];
bool ultimoBtn[11];
unsigned long tempoBtn[11];

void setup() {
  Serial.begin(115200);
  for (byte i = 0; i < 11; i++) {
    pinMode(BTNS[i], INPUT_PULLUP);  // botao entre pino e GND, sem resistor
    ultimoBtn[i] = false;
  }
  for (byte i = 0; i < 4; i++) ultimoPot[i] = lerPot(i);

  Serial.println(F("=== LauraDeck Nano - teste ==="));
  Serial.println(F("Valores iniciais dos pots:"));
  for (byte i = 0; i < 4; i++) {
    Serial.print(F("  ")); Serial.print(NOME_POT[i]);
    Serial.print(F(": ")); Serial.println(ultimoPot[i]);
  }
  Serial.println(F("Gire os pots e aperte os botoes..."));
}

void loop() {
  for (byte i = 0; i < 11; i++) {
    bool apertado = digitalRead(BTNS[i]) == LOW;
    if (apertado != ultimoBtn[i] && millis() - tempoBtn[i] > DEBOUNCE) {
      ultimoBtn[i] = apertado;
      tempoBtn[i] = millis();
      Serial.print(NOME_BTN[i]);
      Serial.println(apertado ? F(" -> APERTADO") : F(" -> solto"));
    }
  }

  for (byte i = 0; i < 4; i++) {
    int v = lerPot(i);
    if (abs(v - ultimoPot[i]) > LIMIAR_POT) {
      ultimoPot[i] = v;
      Serial.print(NOME_POT[i]); Serial.print(F(": ")); Serial.println(v);
    }
  }

  delay(5);
}
