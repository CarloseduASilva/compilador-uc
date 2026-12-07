// Tabuada de n: dois for aninhados, o de dentro conta os múltiplos.
{
  int n;
  int i;
  int k;

  read(n);
  for (i = 1; i <= 10; i += 1) {
    k = 0;
    for (; k < i; k += 1) ;      // partes do for podem ser omitidas
    print(n * k);
  }
}
