// Erro semântico: o passo do for usa uma variável que não existe.
{
  int i;
  for (i = 0; i < 3; k += 1)
    print(i);
}
