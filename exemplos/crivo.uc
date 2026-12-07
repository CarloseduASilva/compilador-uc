// Crivo de Eratóstenes: imprime os primos menores que n (2 <= n <= 100).
// Usa as duas extensões: for (com passo j += i) e atribuição composta.
{
  int[100] composto;
  int n;
  int i;
  int j;

  read(n);
  for (i = 0; i < n; i += 1)
    composto[i] = 0;

  for (i = 2; i * i < n; i += 1) {
    if (composto[i] == 0) {
      for (j = i * i; j < n; j += i)
        composto[j] = 1;
    }
  }

  for (i = 2; i < n; i += 1) {
    if (composto[i] == 0)
      print(i);
  }
}
