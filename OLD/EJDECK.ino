// --- Configuração --- //
const int potPins[6] = {A0, A1, A2, A3, A4, A5};
const int btnPins[8] = {2, 3, 4, 5, 6, 7, 8, 9};

// LEDs
const int ledDeej = 10;
const int ledColor = 11;
const int ledShift = 12;

int potValues[6];
int lastPotValues[6];

int btnValues[8];
int lastBtnValues[8];

int mode = 0;  // 0 = Deej, 1 = Color
int shift = 0; // 0 = Off, 1 = On

const int potThreshold = 8; // tolerância para evitar ruído

// Calibração (mínimos e máximos reais medidos)
const int potMin[6] = {17, 7, 0, 0, 0, 6};
const int potMax[6] = {1019, 1022, 1023, 1023, 1021, 1003};

// --- Função de leitura suavizada --- //
int lerPotSuave(int pin) {
  long soma = 0;
  const int n = 5; // quantidade de amostras
  for (int i = 0; i < n; i++) {
    soma += analogRead(pin);
    delayMicroseconds(200); // pequeno intervalo entre leituras
  }
  return soma / n;
}

void setup() {
  Serial.begin(115200);

  for (int i = 0; i < 6; i++) {
    pinMode(potPins[i], INPUT);
    int leitura = lerPotSuave(potPins[i]);
    leitura = constrain(leitura, potMin[i], potMax[i]);
    potValues[i] = lastPotValues[i] = map(leitura, potMin[i], potMax[i], 0, 1023);
  }

  for (int i = 0; i < 8; i++) {
    pinMode(btnPins[i], INPUT_PULLUP);
    btnValues[i] = lastBtnValues[i] = !digitalRead(btnPins[i]);
  }

  // Configurar LEDs
  pinMode(ledDeej, OUTPUT);
  pinMode(ledColor, OUTPUT);
  pinMode(ledShift, OUTPUT);

  atualizarLEDs();
  enviarEstado();
}

void loop() {
  bool mudou = false;

  // --- Verificar potenciômetros --- //
  for (int i = 0; i < 6; i++) {
    int leitura = lerPotSuave(potPins[i]);
    leitura = constrain(leitura, potMin[i], potMax[i]);
    leitura = map(leitura, potMin[i], potMax[i], 0, 1023);

    if (abs(leitura - lastPotValues[i]) > potThreshold) {
      potValues[i] = leitura;
      lastPotValues[i] = leitura;
      mudou = true;
    }
  }

  // --- Verificar botões --- //
  for (int i = 0; i < 8; i++) {
    int leitura = !digitalRead(btnPins[i]);
    if (leitura != lastBtnValues[i]) {
      btnValues[i] = leitura;
      lastBtnValues[i] = leitura;
      mudou = true;

      // Botão 7 = troca modo
      if (i == 6 && leitura == 1) {
        mode = !mode;
        atualizarLEDs();
      }

      // Botão 8 = shift
      if (i == 7) {
        shift = leitura;
        atualizarLEDs();
      }
    }
  }

  if (mudou) enviarEstado();
}

void enviarEstado() {
  Serial.print("P:");
  for (int i = 0; i < 6; i++) {
    Serial.print(potValues[i]);
    if (i < 5) Serial.print(",");
  }

  Serial.print(";B:");
  for (int i = 0; i < 8; i++) {
    Serial.print(btnValues[i]);
    if (i < 7) Serial.print(",");
  }

  Serial.print(";M:");
  Serial.print(mode);

  Serial.print(";S:");
  Serial.println(shift);
}

// --- Função para controlar LEDs --- //
void atualizarLEDs() {
  digitalWrite(ledDeej, mode == 0 ? HIGH : LOW);
  digitalWrite(ledColor, mode == 1 ? HIGH : LOW);
  digitalWrite(ledShift, shift == 1 ? HIGH : LOW);
}
